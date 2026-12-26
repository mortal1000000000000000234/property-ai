<script setup>
import {computed,ref} from 'vue'
import {Printer,FileDown,RefreshCw} from 'lucide-vue-next'
import logo from './logo.svg'
const props=defineProps(['rows','region','month','source'])
const note=ref('')
const stamp=ref(new Date())
const money=n=>n.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2})
const total=(rows,j)=>rows.reduce((s,r)=>s+r.values[j],0)
const sums=computed(()=>[0,1,2,3].map(j=>total(props.rows,j)/(j===3?props.rows.length:1)))
const sorted=computed(()=>[...props.rows].sort((a,b)=>b.values[0]-a.values[0]))
const risk=computed(()=>[...props.rows].sort((a,b)=>a.values[3]-b.values[3])[0])
const trend=computed(()=>Array.from({length:Math.min(props.month,6)},(_,i)=>{
 const m=props.month-Math.min(props.month,6)+i+1
 return {m,value:total(props.source(m),0)}
}))
const delta=computed(()=>props.month>1?(sums.value[0]/trend.value.at(-2).value-1)*100:null)
const percent=n=>(n*100/sums.value[0]).toFixed(1)+'%'
function printReport(){
 const old=document.title
 document.title=props.region+'运营月报-2026-'+props.month
 window.print()
 document.title=old
}
function exportSheet(){
 const lines=[['园区运营月报',props.region,'2026年'+props.month+'月','模拟数据'],['园区','采购支出(元)','采购占比','未完成工单','未解除告警','巡逻完成率'],...sorted.value.map(({p,values:v})=>[p,v[0],percent(v[0]),v[1],v[2],v[3]+'%']),['合计',sums.value[0].toFixed(2),'100%',sums.value[1],sums.value[2],sums.value[3]+'%']]
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.map(row=>row.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}))
 a.download=props.region+'运营月报2026-'+props.month+'.csv'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
</script>
<template>
<div class="reports">
<div class="controls"><button @click="stamp=new Date()"><RefreshCw/>重新生成</button><button @click="exportSheet"><FileDown/>导出明细 CSV</button><button class="print" @click="printReport"><Printer/>打印 / 保存 PDF</button></div>
<article class="report">
<div class="mast"><img :src="logo">园知 AI　·　运营管理部 <span>内部参阅　 /　 模拟数据</span></div>
<h1>{{region==='全部园区'?'园区':region}}运营月报</h1>
<div class="meta">2026 年 {{month}} 月　 /　 {{rows.length}} 个园区 <span>生成于 {{stamp.toLocaleString('zh-CN',{hour12:false})}}</span></div>
<div class="summary"><b>管理摘要</b><p>本月采购支出 {{money(sums[0])}} 元<template v-if="delta!==null">，环比{{delta>=0?'增加':'减少'}} {{Math.abs(delta).toFixed(2)}}%</template>。<template v-if="rows.length>1">{{sorted[0].p}}园区支出最高，占总额的 {{percent(sorted[0].values[0])}}。</template>{{risk.p}}园区巡逻完成率为 {{risk.values[3]}}%，{{risk.values[3]<98?'低于演示目标 98%，建议优先复核漏巡记录。':'达到 98% 的演示目标。'}}</p></div>
<div class="numbers"><div v-for="(label,i) in ['采购支出（万元）','未完成工单（单）','未解除告警（条）','巡逻完成率']" :key="label">{{label}}<strong>{{i===0?(sums[0]/10000).toFixed(2):i===3?sums[3]+'%':sums[i]}}</strong></div></div>
<div class="plots">
<div><h3>采购支出趋势 <small>万元</small></h3>
<div class="columns"><div v-for="t in trend" :key="t.m"><b>{{(t.value/10000).toFixed(2)}}</b><i :style="{height:80*t.value/sums[0]+'px'}"></i>{{t.m}}月</div></div></div>
<div><h3>巡逻完成率 <small>目标 98%</small></h3>
<div v-for="r in rows" :key="r.p" class="bar">{{r.p}}<div><i :style="{width:r.values[3]+'%',background:r.values[3]<98?'#ce803a':'#118873'}"></i></div>{{r.values[3]}}%</div></div>
</div>
<h3>园区指标明细 <small>按采购支出降序</small></h3>
<div class="overflow"><table><thead><tr><th>园区</th><th>采购支出（元）</th><th>支出占比</th><th>未完成工单</th><th>未解除告警</th><th>巡逻完成率</th></tr></thead>
<tbody><tr v-for="r in sorted" :key="r.p"><td>{{r.p}}</td><td>{{money(r.values[0])}}</td><td>{{percent(r.values[0])}}</td><td>{{r.values[1]}}</td><td>{{r.values[2]}}</td><td :class="{warn:r.values[3]<98}">{{r.values[3]}}%</td></tr>
<tr class="sum"><td>合计</td><td>{{money(sums[0])}}</td><td>100%</td><td>{{sums[1]}}</td><td>{{sums[2]}}</td><td>{{sums[3]}}%</td></tr></tbody></table></div>
<h3>下月行动建议</h3>
<p>工程部优先核实 {{sums[2]}} 条未解除告警，逐项记录负责人和解除时间。维修主管复核 {{sums[1]}} 单未完成工单，确认接单人与预计完工日。</p>
<p v-if="note">{{note}}</p>
<div class="caption">数据来源为运营总览前端样例。采购按已支付金额统计，工单和告警按所选月份记录的状态统计。各园区每月计划巡逻 100 次，迟到计入完成。演示中仅采购金额随月份变化。</div>
<div class="mast bottom">园知 AI　 /　 2026 · {{month}} <span>运营管理部　　审核人 __________</span></div>
</article>
<label>管理批注（可选，随报表打印）<textarea v-model="note" placeholder="输入需要补充的说明…" maxlength="140"></textarea></label>
</div>
</template>
<style scoped>
.reports{max-width:900px;margin:auto;padding:22px 20px 50px}
.controls,.mast,.meta,.bar,h3{display:flex;align-items:center;gap:9px}
.controls{justify-content:flex-end;margin-bottom:16px;flex-wrap:wrap}
.controls button{padding:10px 14px;background:white;border:1px solid #dbe6e3;border-radius:8px;font-size:14px}
.controls .print{background:#096957;color:white}
.report{background:white;padding:35px 5%;box-shadow:0 5px 24px #12302b10;color:#173448;font-size:14px;font-variant-numeric:tabular-nums;border-top:5px solid #0b715f}
.mast{font-weight:600;color:#116c5c}
.mast img{width:27px}
span,small{margin-left:auto;font-size:12px;color:#62747f;font-weight:400}
h1{font-size:31px;margin:22px 0 6px}
.meta{color:#637681;font-size:13px;flex-wrap:wrap}
.summary{margin:22px 0;background:#eef7f4;border-left:3px solid #09816a;padding:14px 18px}
p{line-height:1.8;margin-top:5px;overflow-wrap:anywhere;white-space:pre-wrap}
.numbers,.plots{display:grid;grid-template-columns:repeat(4,1fr);font-size:13px}
.numbers div{border-right:1px solid #dce5e9;padding-left:14px;color:#536773}
.numbers div:last-child{border:0}
strong{display:block;font-size:26px;margin-top:7px;color:#173448}
.plots{grid-template-columns:1fr 1fr;gap:30px;border-block:1px solid #dce5e9;margin-top:22px;padding-bottom:16px}
h3{font-size:16px;margin:19px 0 12px}
.columns{height:129px;display:flex;align-items:end;justify-content:space-around;background:repeating-linear-gradient(0deg,transparent 0 31px,#edf2f5 31px 32px);font-size:11px}
.columns div{text-align:center}
.columns i{display:block;width:26px;background:#94b8c5;margin:6px auto;border-radius:3px 3px 0 0}
.columns div:last-child i,.sum{background:#096957;color:white}
.bar{height:26px}
.bar div{flex:1;background:#eff3f5}
.bar i{display:block;height:8px}
.overflow{overflow:auto}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:13px}
th,td{text-align:right;padding:8px;border-bottom:1px solid #dee7e7}
th:first-child,td:first-child{text-align:left}
th{background:#19394a;color:white;font-weight:500}
.warn{color:#aa530c;font-weight:700}
.caption,.bottom,label{color:#607681;font-size:12px;margin-top:18px;line-height:1.7}
.bottom{border-top:1px solid #dce5e9;padding-top:12px}
label{display:block}
textarea{border:1px solid #ccc;border-radius:9px;background:white;padding:12px;margin-top:8px}
@media screen and (max-width:740px){.plots,.numbers{grid-template-columns:1fr;gap:5px}.numbers{grid-template-columns:1fr 1fr;gap:14px}.reports{padding:12px}.controls button{font-size:12px;padding:7px}.meta span{margin:0}.report{padding:18px 12px}.columns{font-size:10px}.columns i{width:20px}}
@page{size:A4 portrait;margin:10mm}
@media print{.controls,label{display:none}.reports,.report{padding:0;margin:0;box-shadow:none;max-width:none;print-color-adjust:exact;-webkit-print-color-adjust:exact}.report{font-size:13px;padding-top:10px}.overflow{overflow:visible}th,td{padding:6px}.summary{margin:12px 0}h3{margin-top:13px}.plots{margin-top:12px}.caption,.bottom{margin-top:10px}body{margin:0}}
</style>
