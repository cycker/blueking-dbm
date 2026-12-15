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

from django.utils.translation import gettext_lazy as _
from rest_framework.response import Response

from backend.dbm_aiagent.mcp_tools.common.auth_parser.base import auth_default
from backend.dbm_aiagent.mcp_tools.common.impl.redis_keystat import (
    get_redis_keystat_details,
    get_redis_keystat_rank,
    query_redis_keystat_records,
)
from backend.dbm_aiagent.mcp_tools.common.serializers.redis_keystat import (
    GetRedisKeystatDetailsInputSerializer,
    GetRedisKeystatDetailsOutputSerializer,
    GetRedisKeystatRankInputSerializer,
    GetRedisKeystatRankOutputSerializer,
    QueryRedisKeystatRecordsInputSerializer,
    QueryRedisKeystatRecordsOutputSerializer,
)
from backend.dbm_aiagent.mcp_tools.constants import DBMMCPTags, DBMMcpTools
from backend.dbm_aiagent.mcp_tools.decorators import mcp_tools_api_decorator
from backend.dbm_aiagent.mcp_tools.views import McpToolsViewSet
from backend.iam_app.handlers.drf_perm.base import DBManagePermission
from backend.iam_app.handlers.drf_perm.mcp import McpIsDbaPermission


class Team2AdminRedisKeystatMcpToolsViewSet(McpToolsViewSet):
    """team2admin-mcp Redis 内存分析结果查询。"""

    default_permission_class = [DBManagePermission()]

    @mcp_tools_api_decorator(
        description=str(
            _(
                "查询 Redis 内存分析（keystat）历史记录列表。"
                "支持按 bk_biz_id、cluster_id、immute_domain、ticket_id、record_id、status 及时间范围过滤，按创建时间倒序分页返回。"
                "拿到 record_id 后可调用 get_redis_keystat_details 和 get_redis_keystat_rank 查看分析结果。"
            )
        ),
        request_slz=QueryRedisKeystatRecordsInputSerializer,
        response_slz=QueryRedisKeystatRecordsOutputSerializer,
        permission_classes=[McpIsDbaPermission],
        mcp_auth_parser=auth_default,
        tags=[DBMMCPTags.READ],
        mcp=[DBMMcpTools.TEAM2ADMIN_MCP],
        name_prefix="team2admin",
    )
    def query_redis_keystat_records(self, request, *args, **kwargs):
        p = self.params_validate(self.get_serializer_class())
        return Response(
            query_redis_keystat_records(
                bk_biz_id=p.get("bk_biz_id"),
                cluster_id=p.get("cluster_id"),
                immute_domain=p.get("immute_domain") or None,
                ticket_id=p.get("ticket_id"),
                record_id=p.get("record_id"),
                status=p.get("status") or None,
                start_time=p.get("start_time"),
                end_time=p.get("end_time"),
                offset=p.get("offset") or 0,
                limit=p.get("limit") or 50,
            )
        )

    @mcp_tools_api_decorator(
        description=str(
            _(
                "查看指定 record_id 的 Redis 内存分析详情（按 Key 前缀/模式聚合的内存占用、数量、TTL、空闲时间等）。"
                "默认按 mem_used_bytes 降序返回，支持按 key_type、key_name 过滤及分页。"
            )
        ),
        request_slz=GetRedisKeystatDetailsInputSerializer,
        response_slz=GetRedisKeystatDetailsOutputSerializer,
        permission_classes=[McpIsDbaPermission],
        mcp_auth_parser=auth_default,
        tags=[DBMMCPTags.READ],
        mcp=[DBMMcpTools.TEAM2ADMIN_MCP],
        name_prefix="team2admin",
    )
    def get_redis_keystat_details(self, request, *args, **kwargs):
        p = self.params_validate(self.get_serializer_class())
        return Response(
            get_redis_keystat_details(
                record_id=p["record_id"],
                key_type=p.get("key_type") or None,
                key_name=p.get("key_name") or None,
                ordering=p.get("ordering") or "-mem_used_bytes",
                offset=p.get("offset") or 0,
                limit=p.get("limit") or 100,
            )
        )

    @mcp_tools_api_decorator(
        description=str(
            _(
                "查看指定 record_id 的 Redis 内存分析大 Key 排行榜。"
                "默认按 memory_size 降序返回，支持按 key_type、key_name 过滤及分页。"
            )
        ),
        request_slz=GetRedisKeystatRankInputSerializer,
        response_slz=GetRedisKeystatRankOutputSerializer,
        permission_classes=[McpIsDbaPermission],
        mcp_auth_parser=auth_default,
        tags=[DBMMCPTags.READ],
        mcp=[DBMMcpTools.TEAM2ADMIN_MCP],
        name_prefix="team2admin",
    )
    def get_redis_keystat_rank(self, request, *args, **kwargs):
        p = self.params_validate(self.get_serializer_class())
        return Response(
            get_redis_keystat_rank(
                record_id=p["record_id"],
                key_type=p.get("key_type") or None,
                key_name=p.get("key_name") or None,
                ordering=p.get("ordering") or "-memory_size",
                offset=p.get("offset") or 0,
                limit=p.get("limit") or 100,
            )
        )
