export const examples=[
 [['采购分析','上个月武汉园区采购花了多少钱？'],['维修工单','目前各园区还有多少未完成的工单？'],['设备告警','苏州园区有哪些尚未解除的设备告警？'],['安保巡逻','本月广州园区的巡逻完成率是多少？']],
 [['采购分析','上月哪个园区每平方米采购成本最高？'],['维修工单','上月上海园区平均维修时长是多少？'],['设备告警','目前成都园区有几条未解除的告警？'],['安保巡逻','上个月各园区分别漏巡了几次？']],
 [['采购分析','列出本月上海园区的采购明细'],['维修工单','列出武汉园区当前待接单的维修工单'],['设备告警','上月广州园区一共有几条设备告警？'],['安保巡逻','本月成都园区有几次巡逻迟到？']]
]
const intents={purchase_statistics:'采购统计',purchase_details:'采购明细',work_order_statistics:'工单统计',work_order_list:'工单列表',device_alarms:'设备告警',patrol_statistics:'巡逻统计',clarify:'请明确想查询的内容',unsupported:'当前无法处理这个问题'}
const metrics={total_amount:'采购总金额',paid_orders:'实付订单数',yuan_per_m2:'每平方米采购成本',yuan_per_employee:'人均采购成本',count:'数量',avg_closed_minutes:'平均处理时长',overdue_closed:'超时完工数',completion_pct:'巡逻完成率',planned:'应巡次数',on_time:'准时次数',late:'迟到次数',missed:'漏巡次数',details:'明细'}
const filters={paid:'已支付',cancelled:'已取消',waiting:'待接单',working:'处理中',open:'未完成',closed:'已完成',active:'未解除',resolved:'已解除'}
const ops={aggregate:'汇总',by_project:'按园区分别展示',highest:'最高',lowest:'最低'}
export function describe(r){
 if(!r)return {}
 let scope=r.project_scope==='all'?'全部园区':r.project_name
 let when=r.time_range==='snapshot'?'当前快照':r.month?.replace(/^(\d+)-(\d+)$/,'$1 年 $2 月')
 const missing='待补充'
 return {title:intents[r.intent],items:[
 ['园区范围',scope||missing],['时间范围',when||missing],['查询指标',metrics[r.metric]||missing],
 ['查询方式',[filters[r.status_filter],r.metric==='details'?'列出明细':ops[r.operation]].filter(Boolean).join(' · ')||missing]
 ]}
}
export function errorText(code,status){
 return ({model_timeout:'模型响应超时，请稍后重试。',model_not_configured:'请先配置 DeepSeek 密钥并重启 AI 服务。',model_invalid_intent:'模型返回的参数不符合规则，请尝试换一种问法。',model_rate_limited:'模型调用过于频繁，请稍后再试。',model_auth_failed:'模型认证失败，请检查密钥。',model_insufficient_balance:'模型账户余额不足。',platform_unreachable:'无法读取园区目录，请检查 8001 平台服务。'})[code]|| (status===422?'请输入 1 至 400 字的完整问题。':'请求暂时失败，请检查服务后重试。')
}
