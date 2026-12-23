# -*- coding: utf-8 -*-
"""
TencentBlueKing is pleased to support the open source community by making 蓝鲸智云-DB管理系统(BlueKing-BK-DBM) available.
Copyright (C) 2017-2023 THL A29 Limited, a Tencent company. All rights reserved.
Licensed under the MIT License (the "License"); you may not use this file except in compliance with the License.
You may obtain a copy of the License at https://opensource.org/licenses/MIT
Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on
an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the
specific language governing permissions and limitations under the License.
"""
import logging
import re
from collections import defaultdict
from typing import Dict, List, Optional

from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext_lazy as _

from backend.components import CCApi
from backend.db_services.cmdb.biz import get_or_create_resource_module

logger = logging.getLogger("root")

BATCH_SIZE = 500


def parse_ips(raw_ips: Optional[List[str]] = None, ip_file: Optional[str] = None) -> List[str]:
    ips: List[str] = []
    if raw_ips:
        for item in raw_ips:
            ips.extend(token for token in re.split(r"[\s,;]+", item.strip()) if token)

    if ip_file:
        with open(ip_file, "r", encoding="utf-8") as f:
            for line in f:
                ips.extend(token for token in re.split(r"[\s,;]+", line.strip()) if token)

    # Deduplicate while preserving input order
    return list(dict.fromkeys(ips))


def _query_hosts_by_ips(ips: List[str], bk_cloud_id: int) -> List[Dict]:
    hosts: List[Dict] = []
    for i in range(0, len(ips), BATCH_SIZE):
        batch = ips[i : i + BATCH_SIZE]
        params = {
            "fields": ["bk_host_id", "bk_host_innerip", "bk_cloud_id"],
            "host_property_filter": {
                "condition": "AND",
                "rules": [
                    {"field": "bk_host_innerip", "operator": "in", "value": batch},
                    {"field": "bk_cloud_id", "operator": "equal", "value": bk_cloud_id},
                ],
            },
            "page": {"start": 0, "limit": BATCH_SIZE},
        }
        resp = CCApi.list_hosts_without_biz(params, use_admin=True)
        hosts.extend(resp.get("info", []))
    return hosts


def _query_host_biz_relations(bk_host_ids: List[int]) -> List[Dict]:
    relations: List[Dict] = []
    for i in range(0, len(bk_host_ids), BATCH_SIZE):
        batch = bk_host_ids[i : i + BATCH_SIZE]
        resp = CCApi.find_host_biz_relations({"bk_host_id": batch}, use_admin=True) or []
        relations.extend(resp)
    return relations


def remove_hosts_from_resource_idle_module(
    ips: List[str],
    bk_cloud_id: int = 0,
    resource_module_id: Optional[int] = None,
    dry_run: bool = False,
) -> Dict[str, List]:
    """
    对于同时位于 CMDB 多个模块且包含 resource.idle.module 的主机，将其从 resource.idle.module 中移除。
    """
    target_ips = parse_ips(raw_ips=ips)
    if not target_ips:
        return {"removed": [], "skipped": [], "not_found": [], "failed": []}

    idle_module_id = resource_module_id or get_or_create_resource_module()
    hosts = _query_hosts_by_ips(target_ips, bk_cloud_id=bk_cloud_id)

    ip_to_host = {h["bk_host_innerip"]: h for h in hosts}
    not_found = [ip for ip in target_ips if ip not in ip_to_host]
    for ip in not_found:
        logger.warning("IP not found in CMDB (bk_cloud_id=%s): %s", bk_cloud_id, ip)

    host_ids = [h["bk_host_id"] for h in hosts]
    relations = _query_host_biz_relations(host_ids) if host_ids else []

    host_modules: Dict[int, List[int]] = defaultdict(list)
    host_biz: Dict[int, int] = {}
    for rel in relations:
        hid = rel["bk_host_id"]
        mid = rel["bk_module_id"]
        host_biz[hid] = rel["bk_biz_id"]
        if mid not in host_modules[hid]:
            host_modules[hid].append(mid)

    removed: List[Dict] = []
    skipped: List[Dict] = []
    failed: List[Dict] = []

    for ip in target_ips:
        host = ip_to_host.get(ip)
        if not host:
            continue

        hid = host["bk_host_id"]
        module_ids = host_modules.get(hid, [])
        bk_biz_id = host_biz.get(hid)

        if idle_module_id not in module_ids:
            skipped.append({"ip": ip, "bk_host_id": hid, "reason": "not in resource.idle.module", "modules": module_ids})
            continue

        if len(module_ids) < 2:
            skipped.append(
                {"ip": ip, "bk_host_id": hid, "reason": "only in resource.idle.module", "modules": module_ids}
            )
            continue

        remaining_module_ids = [mid for mid in module_ids if mid != idle_module_id]
        record = {
            "ip": ip,
            "bk_host_id": hid,
            "bk_biz_id": bk_biz_id,
            "old_modules": module_ids,
            "new_modules": remaining_module_ids,
        }

        if dry_run:
            logger.info("[DRY-RUN] would remove %s from resource.idle.module(%s): %s", ip, idle_module_id, record)
            removed.append(record)
            continue

        try:
            CCApi.transfer_host_module(
                {
                    "bk_biz_id": bk_biz_id,
                    "bk_host_id": [hid],
                    "bk_module_id": remaining_module_ids,
                    "is_increment": False,
                },
                use_admin=True,
            )
            logger.info("Removed %s from resource.idle.module(%s): %s", ip, idle_module_id, record)
            removed.append(record)
        except Exception as exc:  # pylint: disable=broad-except
            logger.exception("Failed to remove %s (bk_host_id=%s) from resource.idle.module: %s", ip, hid, exc)
            failed.append({**record, "error": str(exc)})

    return {
        "removed": removed,
        "skipped": skipped,
        "not_found": not_found,
        "failed": failed,
    }


class Command(BaseCommand):
    help = _("将同时位于 CMDB 多个模块且包含 resource.idle.module 的主机从 resource.idle.module 中移除")

    def add_arguments(self, parser):
        parser.add_argument(
            "--ips",
            nargs="+",
            default=[],
            help=_("待处理的 IP 列表，支持空格或逗号分隔，例如 --ips 1.1.1.1,2.2.2.2"),
        )
        parser.add_argument(
            "--ip-file",
            type=str,
            default=None,
            help=_("包含待处理 IP 的文件路径（每行一个 IP 或逗号分隔）"),
        )
        parser.add_argument(
            "--bk-cloud-id",
            type=int,
            default=0,
            help=_("云区域 ID，默认为 0"),
        )
        parser.add_argument(
            "--resource-module-id",
            type=int,
            default=None,
            help=_("可选，手动指定 resource.idle.module 的模块 ID；默认自动读取系统配置"),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=_("仅演练打印将要变更的主机，不实际调用 CMDB 修改模块"),
        )

    def handle(self, *args, **options):
        ips = parse_ips(raw_ips=options["ips"], ip_file=options["ip_file"])
        if not ips:
            raise CommandError("请通过 --ips 或 --ip-file 提供至少一个 IP")

        result = remove_hosts_from_resource_idle_module(
            ips=ips,
            bk_cloud_id=options["bk_cloud_id"],
            resource_module_id=options["resource_module_id"],
            dry_run=options["dry_run"],
        )

        prefix = "[DRY-RUN] " if options["dry_run"] else ""
        self.stdout.write(
            f"{prefix}removed={len(result['removed'])}, "
            f"skipped={len(result['skipped'])}, "
            f"not_found={len(result['not_found'])}, "
            f"failed={len(result['failed'])}"
        )
        for item in result["removed"]:
            self.stdout.write(
                f"{prefix}REMOVED ip={item['ip']} host_id={item['bk_host_id']} "
                f"biz={item['bk_biz_id']} {item['old_modules']} -> {item['new_modules']}"
            )
        for item in result["skipped"]:
            self.stdout.write(
                f"SKIPPED ip={item['ip']} host_id={item['bk_host_id']} "
                f"reason={item['reason']} modules={item['modules']}"
            )
        for ip in result["not_found"]:
            self.stdout.write(f"NOT_FOUND ip={ip}")
        for item in result["failed"]:
            self.stderr.write(f"FAILED ip={item['ip']} host_id={item['bk_host_id']} error={item['error']}")
