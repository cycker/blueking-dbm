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
from unittest.mock import MagicMock, patch

from backend.dbm_aiagent.mcp_tools.common.impl import redis_keystat as mod


def _make_queryset(rows):
    qs = MagicMock()
    qs.filter.return_value = qs
    qs.order_by.return_value = qs
    qs.count.return_value = len(rows)
    values_qs = MagicMock()
    values_qs.__getitem__.side_effect = lambda s: rows[s]
    qs.values.return_value = values_qs
    return qs


class TestQueryRedisKeystatRecords:
    @patch.object(mod, "ReportRecord")
    def test_filters_and_pagination(self, mock_model):
        rows = [
            {"record_id": 10, "ticket_id": 100, "bk_biz_id": 3, "immute_domain": "a.redis.db", "status": "FINISHED"},
            {"record_id": 9, "ticket_id": 99, "bk_biz_id": 3, "immute_domain": "a.redis.db", "status": "FINISHED"},
        ]
        qs = _make_queryset(rows)
        mock_model.objects.all.return_value = qs

        start = datetime(2026, 12, 1, 0, 0, 0)
        end = datetime(2026, 12, 15, 0, 0, 0)
        result = mod.query_redis_keystat_records(
            bk_biz_id=3,
            cluster_id=12,
            immute_domain="a.redis.db",
            ticket_id=100,
            record_id=10,
            status="FINISHED",
            start_time=start,
            end_time=end,
            offset=1,
            limit=1,
        )

        assert result == {"total": 2, "items": [rows[1]]}
        qs.filter.assert_any_call(bk_biz_id=3)
        qs.filter.assert_any_call(cluster_id=12)
        qs.filter.assert_any_call(immute_domain="a.redis.db")
        qs.filter.assert_any_call(ticket_id=100)
        qs.filter.assert_any_call(record_id=10)
        qs.filter.assert_any_call(status="FINISHED")
        qs.filter.assert_any_call(create_at__gte=start)
        qs.filter.assert_any_call(create_at__lte=end)
        qs.order_by.assert_called_once_with("-create_at")


class TestGetRedisKeystatDetails:
    @patch.object(mod, "ReportItem")
    def test_details_query(self, mock_model):
        rows = [
            {"id": 1, "record_id": 10, "key_name": "user:*", "key_type": "hash", "mem_used_bytes": 1024},
        ]
        qs = _make_queryset(rows)
        mock_model.objects.filter.return_value = qs

        result = mod.get_redis_keystat_details(
            record_id=10,
            key_type="hash",
            key_name="user",
            ordering="-mem_used_bytes",
            offset=0,
            limit=50,
        )

        assert result == {"record_id": 10, "total": 1, "items": rows}
        mock_model.objects.filter.assert_called_once_with(record_id=10)
        qs.filter.assert_any_call(key_type="hash")
        qs.filter.assert_any_call(key_name__icontains="user")
        qs.order_by.assert_called_once_with("-mem_used_bytes")


class TestGetRedisKeystatRank:
    @patch.object(mod, "RankItem")
    def test_rank_query(self, mock_model):
        rows = [
            {"id": 2, "record_id": 10, "key_name": "big:key", "key_type": "string", "memory_size": 4096},
        ]
        qs = _make_queryset(rows)
        mock_model.objects.filter.return_value = qs

        result = mod.get_redis_keystat_rank(
            record_id=10,
            key_type="string",
            key_name="big",
            ordering="-memory_size",
            offset=0,
            limit=20,
        )

        assert result == {"record_id": 10, "total": 1, "items": rows}
        mock_model.objects.filter.assert_called_once_with(record_id=10)
        qs.filter.assert_any_call(key_type="string")
        qs.filter.assert_any_call(key_name__icontains="big")
        qs.order_by.assert_called_once_with("-memory_size")
