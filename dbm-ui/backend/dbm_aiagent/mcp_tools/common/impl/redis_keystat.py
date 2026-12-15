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

from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.db_services.redis.redis_keystat_report.models import RankItem, ReportItem, ReportRecord

MAX_KEYSTAT_OFFSET = 10000
MAX_KEYSTAT_LIMIT = 500

RECORD_FIELDS = (
    "record_id",
    "ticket_id",
    "root_id",
    "bk_biz_id",
    "cluster_id",
    "cluster_type",
    "immute_domain",
    "cluster_shard_num",
    "analyzed_shard_num",
    "analysis_time",
    "redis_version",
    "source_type",
    "source_role",
    "source_addr_list",
    "atime_available",
    "sampling_ratio",
    "status",
    "current_progress",
    "exec_ip",
    "keystat_report_rows_num",
    "keystat_rank_rows_num",
    "creator",
    "create_at",
    "update_at",
)

REPORT_ITEM_FIELDS = (
    "id",
    "record_id",
    "key_name",
    "key_type",
    "key_class",
    "count",
    "count_with_ttl",
    "member_max_count",
    "avg_key_length",
    "avg_ttl",
    "avg_ttl_human",
    "min_idletime",
    "min_idletime_human",
    "min_idletime_show",
    "avg_key_used_bytes",
    "mem_used_bytes",
    "mem_used_pct",
    "create_at",
)

RANK_ITEM_FIELDS = (
    "id",
    "record_id",
    "key_name",
    "key_type",
    "rank_value",
    "ttl",
    "ttl_human",
    "atime",
    "member",
    "member_len",
    "key_length",
    "value_size",
    "db",
    "memory_size",
    "create_at",
)

REPORT_ITEM_ORDERING_FIELDS = frozenset(
    {
        "mem_used_bytes",
        "-mem_used_bytes",
        "mem_used_pct",
        "-mem_used_pct",
        "count",
        "-count",
        "avg_key_used_bytes",
        "-avg_key_used_bytes",
        "avg_ttl",
        "-avg_ttl",
        "min_idletime",
        "-min_idletime",
    }
)

RANK_ITEM_ORDERING_FIELDS = frozenset(
    {
        "memory_size",
        "-memory_size",
        "value_size",
        "-value_size",
        "member",
        "-member",
        "key_length",
        "-key_length",
        "rank_value",
        "-rank_value",
        "ttl",
        "-ttl",
    }
)


def query_redis_keystat_records(
    *,
    bk_biz_id: Optional[int] = None,
    cluster_id: Optional[int] = None,
    immute_domain: Optional[str] = None,
    ticket_id: Optional[int] = None,
    record_id: Optional[int] = None,
    status: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    offset: int = 0,
    limit: int = 50,
) -> Dict[str, Any]:
    """Query Redis memory analysis records (ReportRecord)."""
    qs = ReportRecord.objects.all()
    if bk_biz_id is not None:
        qs = qs.filter(bk_biz_id=bk_biz_id)
    if cluster_id is not None:
        qs = qs.filter(cluster_id=cluster_id)
    if immute_domain:
        qs = qs.filter(immute_domain=immute_domain)
    if ticket_id is not None:
        qs = qs.filter(ticket_id=ticket_id)
    if record_id is not None:
        qs = qs.filter(record_id=record_id)
    if status:
        qs = qs.filter(status=status)
    if start_time is not None:
        qs = qs.filter(create_at__gte=start_time)
    if end_time is not None:
        qs = qs.filter(create_at__lte=end_time)

    total = qs.count()
    items: List[Dict[str, Any]] = list(
        qs.order_by("-create_at").values(*RECORD_FIELDS)[offset : offset + limit]
    )
    return {"total": total, "items": items}


def get_redis_keystat_details(
    *,
    record_id: int,
    key_type: Optional[str] = None,
    key_name: Optional[str] = None,
    ordering: str = "-mem_used_bytes",
    offset: int = 0,
    limit: int = 100,
) -> Dict[str, Any]:
    """Query Redis memory analysis report details (ReportItem) for a record_id."""
    qs = ReportItem.objects.filter(record_id=record_id)
    if key_type:
        qs = qs.filter(key_type=key_type)
    if key_name:
        qs = qs.filter(key_name__icontains=key_name)

    total = qs.count()
    items: List[Dict[str, Any]] = list(
        qs.order_by(ordering).values(*REPORT_ITEM_FIELDS)[offset : offset + limit]
    )
    return {"record_id": record_id, "total": total, "items": items}


def get_redis_keystat_rank(
    *,
    record_id: int,
    key_type: Optional[str] = None,
    key_name: Optional[str] = None,
    ordering: str = "-memory_size",
    offset: int = 0,
    limit: int = 100,
) -> Dict[str, Any]:
    """Query Redis memory analysis big-key ranking (RankItem) for a record_id."""
    qs = RankItem.objects.filter(record_id=record_id)
    if key_type:
        qs = qs.filter(key_type=key_type)
    if key_name:
        qs = qs.filter(key_name__icontains=key_name)

    total = qs.count()
    items: List[Dict[str, Any]] = list(
        qs.order_by(ordering).values(*RANK_ITEM_FIELDS)[offset : offset + limit]
    )
    return {"record_id": record_id, "total": total, "items": items}
