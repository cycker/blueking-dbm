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
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from backend.dbm_tools.management.commands.remove_from_resource_idle_module import (
    parse_ips,
    remove_hosts_from_resource_idle_module,
)

CMD_MODULE = "backend.dbm_tools.management.commands.remove_from_resource_idle_module"


def test_parse_ips_deduplicates_and_splits(tmp_path):
    ip_file = tmp_path / "ips.txt"
    ip_file.write_text("10.0.0.2\n10.0.0.3, 10.0.0.1\n", encoding="utf-8")

    result = parse_ips(raw_ips=["10.0.0.1,10.0.0.2"], ip_file=str(ip_file))
    assert result == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]


@patch(f"{CMD_MODULE}.CCApi.transfer_host_module")
@patch(f"{CMD_MODULE}.CCApi.find_host_biz_relations")
@patch(f"{CMD_MODULE}.CCApi.list_hosts_without_biz")
@patch(f"{CMD_MODULE}.get_or_create_resource_module", return_value=306)
def test_remove_hosts_from_resource_idle_module(
    mock_get_module,
    mock_list_hosts,
    mock_find_relations,
    mock_transfer,
):
    mock_list_hosts.return_value = {
        "info": [
            {"bk_host_id": 1, "bk_host_innerip": "10.0.0.1", "bk_cloud_id": 0},
            {"bk_host_id": 2, "bk_host_innerip": "10.0.0.2", "bk_cloud_id": 0},
            {"bk_host_id": 3, "bk_host_innerip": "10.0.0.3", "bk_cloud_id": 0},
        ]
    }
    mock_find_relations.return_value = [
        # 10.0.0.1: in resource.idle.module(306) AND business module(501) -> should remove 306
        {"bk_biz_id": 100, "bk_host_id": 1, "bk_module_id": 306},
        {"bk_biz_id": 100, "bk_host_id": 1, "bk_module_id": 501},
        # 10.0.0.2: only in resource.idle.module(306) -> should skip
        {"bk_biz_id": 100, "bk_host_id": 2, "bk_module_id": 306},
        # 10.0.0.3: not in resource.idle.module -> should skip
        {"bk_biz_id": 100, "bk_host_id": 3, "bk_module_id": 502},
    ]

    res = remove_hosts_from_resource_idle_module(
        ips=["10.0.0.1", "10.0.0.2", "10.0.0.3", "10.0.0.4"],
        bk_cloud_id=0,
    )

    assert len(res["removed"]) == 1
    assert res["removed"][0]["ip"] == "10.0.0.1"
    assert res["removed"][0]["new_modules"] == [501]
    assert len(res["skipped"]) == 2
    assert res["not_found"] == ["10.0.0.4"]
    assert res["failed"] == []

    mock_transfer.assert_called_once_with(
        {
            "bk_biz_id": 100,
            "bk_host_id": [1],
            "bk_module_id": [501],
            "is_increment": False,
        },
        use_admin=True,
    )


@patch(f"{CMD_MODULE}.CCApi.transfer_host_module")
@patch(f"{CMD_MODULE}.CCApi.find_host_biz_relations")
@patch(f"{CMD_MODULE}.CCApi.list_hosts_without_biz")
@patch(f"{CMD_MODULE}.get_or_create_resource_module", return_value=306)
def test_command_dry_run_does_not_transfer(
    mock_get_module,
    mock_list_hosts,
    mock_find_relations,
    mock_transfer,
):
    mock_list_hosts.return_value = {
        "info": [{"bk_host_id": 1, "bk_host_innerip": "10.0.0.1", "bk_cloud_id": 0}]
    }
    mock_find_relations.return_value = [
        {"bk_biz_id": 100, "bk_host_id": 1, "bk_module_id": 306},
        {"bk_biz_id": 100, "bk_host_id": 1, "bk_module_id": 501},
    ]

    out = StringIO()
    call_command("remove_from_resource_idle_module", "--ips", "10.0.0.1", "--dry-run", stdout=out)

    mock_transfer.assert_not_called()
    assert "[DRY-RUN] removed=1" in out.getvalue()


def test_command_requires_ips():
    with pytest.raises(CommandError):
        call_command("remove_from_resource_idle_module")
