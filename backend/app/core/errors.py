from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# 错误码 -> HTTP 状态；与附录 A 对齐
ERROR_STATUS: dict[str, int] = {
    "VALIDATION_ERROR": 422,
    "BAD_FILTER": 400,
    "AUTH_BAD_CREDENTIAL": 401,
    "AUTH_LOCKED": 423,
    "AUTH_PENDING": 403,
    "AUTH_EXPIRED": 401,
    "AUTH_INVALID": 401,
    "AUTH_FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "ENROLL_NOT_OPEN": 409,
    "ENROLL_FULL": 409,
    "ENROLL_DUP_COURSE": 409,
    "ENROLL_CONFLICT": 409,
    "ENROLL_CLOSED": 409,
    "ENROLL_DROP_LOCKED": 409,
    "SCORE_BAD_STATE": 409,
    "SCORE_LOCKED": 409,
    "APPROVAL_SELF": 403,
    "APPROVAL_DONE": 409,
    "IMPORT_ROW_INVALID": 422,
    "IMPORT_TOO_LARGE": 413,
    "IMPORT_DUPLICATE": 409,
    "NLQ_LOW_CONFIDENCE": 200,
    "NLQ_UNSUPPORTED": 400,
    "RATE_LIMITED": 429,
    "INTERNAL_ERROR": 500,
    "DB_ERROR": 500,
}

ERROR_TEXT: dict[str, str] = {
    "VALIDATION_ERROR": "字段校验失败",
    "BAD_FILTER": "不支持的过滤或排序字段",
    "AUTH_BAD_CREDENTIAL": "用户名或密码错误",
    "AUTH_LOCKED": "账号已锁定，请稍后再试",
    "AUTH_PENDING": "账号待教务审核",
    "AUTH_EXPIRED": "会话已过期，请重新登录",
    "AUTH_INVALID": "会话无效，请重新登录",
    "AUTH_FORBIDDEN": "无此操作权限或超出数据范围",
    "NOT_FOUND": "资源不存在",
    "ENROLL_NOT_OPEN": "教学班未开放选课",
    "ENROLL_FULL": "该教学班已满",
    "ENROLL_DUP_COURSE": "同一学期已选同一课程",
    "ENROLL_CONFLICT": "上课时间冲突",
    "ENROLL_CLOSED": "不在选课窗口",
    "ENROLL_DROP_LOCKED": "已有成绩不可退课",
    "SCORE_BAD_STATE": "成绩状态不允许此操作",
    "SCORE_LOCKED": "已发布成绩不可修改，请走更正流程",
    "APPROVAL_SELF": "不能审批自己提交的单据",
    "APPROVAL_DONE": "单据已处理",
    "IMPORT_ROW_INVALID": "导入行校验失败",
    "IMPORT_TOO_LARGE": "文件或行数超限",
    "IMPORT_DUPLICATE": "数据重复",
    "NLQ_LOW_CONFIDENCE": "没有完全理解问题",
    "NLQ_UNSUPPORTED": "暂不支持这类问法",
    "RATE_LIMITED": "请求过于频繁，请稍后重试",
    "INTERNAL_ERROR": "服务器内部错误",
    "DB_ERROR": "数据库执行失败",
}


@dataclass
class AppError(Exception):
    code: str
    status: int = 400
    message: str = ""
    details: Any = None

    def __post_init__(self) -> None:
        if not self.message:
            self.message = ERROR_TEXT.get(self.code, self.code)
        super().__init__(self.message)

    @classmethod
    def from_code(cls, code: str, message: str = "", details: Any = None) -> AppError:
        return cls(code=code, status=ERROR_STATUS.get(code, 400),
                   message=message or ERROR_TEXT.get(code, code), details=details)

    def to_dict(self, request_id: str | None = None) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
                "request_id": request_id,
            }
        }


def validation_error(fields: dict[str, str]) -> AppError:
    return AppError("VALIDATION_ERROR", 422, "字段校验失败", {"fields": fields})
