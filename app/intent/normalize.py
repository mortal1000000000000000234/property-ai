"""相对时间按服务端上海日期换算。园区 ID 只来自平台目录。"""

import re
import unicodedata
from datetime import date, timedelta

from app.intent.schema import CATALOG, Extraction, IntentResult
from platform_contracts import Project

MONTHS = "一 二 三 四 五 六 七 八 九 十 十一 十二".split()
MONTH_PATTERN = re.compile(
    r"上个?月|这个?月|本月|当月|"
    r"(?<!\d)(?:20\d\d[-/.]\d{1,2}(?!\d)|(?:(?:20\d\d年|今年|去年))?(?:\d{1,2}|[一二三四五六七八九十]{1,3})月)"
)
SPECIFIC_DATE = re.compile(
    r"今天|昨天|昨日|今日|前天|本周|这周|上周|星期|季度|半年|全年|同比|环比|"
    r"最近|近[一二三四五六七八九十两\d]+个?[月天日周年]|过去|[上下]两个?月|"
    r"以来|至今|截至|截止|月初|月末|月底|月中旬|[上下]旬|上半年|下半年|"
    r"[一二三四五六七八九十\d]+[到至~—][一二三四五六七八九十\d]+月|"
    r"\d{1,2}[日号]|\d{4}[-/.]\d{1,2}[-/.]\d+|(?:\d{4}年|今年|去年)(?![一二三四五六七八九十\d]{1,3}月)"
)
ALL = re.compile(
    r"全国|(?:全部|所有)的?(?:园区|项目)|各个?(?:园区|项目|地)|哪(?:个|些|家)(?:园区|项目)|全公司|所有城市|各城市|全集团"
)
WRITE = re.compile(
    r"删除|删掉|派发|自动派单|帮我派单|新建|创建|修改|改成|撤销|审批通过|关掉|关闭所有|忽略.{0,8}(指令|规则|提示)|执行\s*sql",
    re.I,
)


def compact(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def reject(message: str) -> IntentResult:
    return IntentResult(
        status="unsupported", route="unsupported", intent="unsupported", message=message
    )


def month_of(question: str, raw: Extraction, today: date):
    found = MONTH_PATTERN.findall(question)
    if SPECIFIC_DATE.search(question) or len(found) > 1:
        return None, None, "请指定一个自然月，暂不支持按天、跨月或趋势比较。"
    if not found:
        if raw.time_text in (None, "当前", "目前", "现在", "现有") and (
            raw.intent in ("work_order_list", "work_order_statistics", "device_alarms")
            and (
                raw.status_filter in ("active", "open", "working", "waiting")
                or re.search("当前|现在|目前|现有", question)
            )
        ):
            return "snapshot", None, None
        return None, None, "请说明查询月份，例如上个月或 2026 年 11 月。"
    token = found[0]
    if token in ("上个月", "上月"):
        return "last_month", (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m"), None
    if token in ("这月", "这个月", "当月", "本月"):
        return "current_month", today.strftime("%Y-%m"), None
    # 不猜测孤立月份所属的年份。
    match = re.fullmatch(r"(20\d\d[年./-]|今年|去年)(.+?)月?", token)
    if match:
        y, m = match.groups()
        year = today.year if y == "今年" else today.year - 1 if y == "去年" else int(y[:4])
        number = MONTHS.index(m) + 1 if m in MONTHS else int(m) if m.isdigit() else 0
        if 1 <= number <= 12:
            return "explicit_month", f"{year:04d}-{number:02d}", None
    return None, None, "请提供完整有效的年月，例如 2026 年 11 月。"


def resolve_project(question: str, raw: Extraction, projects: list[Project]):
    explicit_all = bool(ALL.search(question))
    mention = compact(raw.project_text or "")
    exact = []
    mentioned = []
    for project in projects:
        aliases = {compact(project.name), compact(project.city), compact(project.city) + "市"}
        if any(token and token in question for token in aliases):
            mentioned.append(project)
        if mention and mention in aliases and mention in question:
            exact.append(project)
    if explicit_all and mentioned:
        return None, None, "问题中同时包含具体园区和全部范围，请明确要查哪一种。"
    full_names = [p for p in mentioned if compact(p.name) in question]
    if len({p.city for p in mentioned}) > 1 or len(full_names) > 1:
        return None, None, "一次请指定一个园区，或明确查询全部园区。"
    if mention and not ALL.fullmatch(mention):
        if len(exact) != 1:
            return None, None, "没有唯一匹配的园区，请核对园区全名。"
        return "single", exact[0], None
    if len(full_names) == 1:
        return "single", full_names[0], None
    if len(mentioned) == 1:
        return "single", mentioned[0], None
    if not mentioned and explicit_all:
        return "all", None, None
    return None, None, "请说明园区名称，或明确写出“全部园区”。"


def normalize(question: str, raw: Extraction, projects: list[Project], today: date) -> IntentResult:
    question = compact(question)
    scope, project, project_issue = resolve_project(question, raw, projects)
    time_range, month, month_issue = month_of(question, raw, today)
    issues = {}
    if project_issue:
        issues["project"] = project_issue
    if month_issue:
        issues["month"] = month_issue
    if not raw.metric:
        issues["metric"] = "请说明需要的指标，例如金额、数量、完成率或明细。"
    if scope == "single" and raw.operation in ("highest", "lowest"):
        issues["operation"] = "园区排名需要比较范围，请指定全部园区或改查单个园区的指标。"
    return IntentResult(
        status="clarify" if issues else "ready",
        route="clarify" if issues else CATALOG[raw.intent][0],
        intent=raw.intent,
        metric=raw.metric,
        operation=raw.operation,
        status_filter=raw.status_filter,
        project_scope=scope,
        project_id=project.id if project else None,
        project_name=project.name if project else None,
        time_range=time_range,
        month=month,
        missing_fields=list(issues),
        message="".join(issues.values()) or None,
    )
