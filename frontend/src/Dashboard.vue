<script setup>
import {ref,computed} from 'vue'
import {LayoutDashboard,Sparkles,ShoppingBag,ClipboardList,RadioTower,ShieldCheck,ArrowUp,ArrowUpRight,X,Download,ChevronRight,Menu,Braces,MapPin,FileChartColumn} from 'lucide-vue-next'
import Report from './Report.vue'
import Campus from './Campus.vue'
import App from './App.vue'
import logo from './logo.svg'
const names=['首页','智能问答','采购分析','维修工单','设备告警','安保巡逻','意图解析','企业报表']
const icons=[LayoutDashboard,Sparkles,ShoppingBag,ClipboardList,RadioTower,ShieldCheck,Braces,FileChartColumn]
const parks=['武汉','上海','苏州','成都','广州']
const region=ref('全部园区'),month=ref(11),tab=ref(0),drawer=ref(false),selected=ref(),search=ref(''),filter=ref('全部'),q=ref(''),chat=ref([])
function navigate(){
 const i=names.indexOf(decodeURIComponent(location.hash.slice(1)))
 tab.value=Math.max(i,0)
 drawer.value=false
 selected.value=null
 search.value=''
 filter.value='全部'
}
window.addEventListener('hashchange',navigate)
navigate()
const units=['元','单','条','%']
const metrics=['采购支出','未完成工单','未解除告警','巡逻完成率']
const colors=['#098a70','#4779cb','#e38a36','#8560ce']
const records=[
 ['消防器材采购','保洁耗材采购','安防设备采购','维修配件采购'],
 ['消防泵压力异常','东门道闸维修','仓库照明检修','排水泵检修'],
 ['配电箱温度过高','烟感探测器离线','消防泵压力异常','排水泵水位异常'],
 ['东门巡逻','仓库巡逻','消防通道巡逻','园区外围巡逻']]
const states=[['已支付','已取消'],['处理中','待接单','已完成'],['未解除','已解除'],['准时','迟到','漏巡']]
function parkData(period){return parks.filter(p=>region.value==='全部园区'||region.value===p).map(p=>{
 const i=parks.indexOf(p)
 return {p,values:[Math.round([116684.36,138201,108300,93660,155220][i]*(1+(period-11)*.03)*100)/100, [2,4,3,1,5][i],[3,2,5,4,2][i], [98,96,94,99,97][i]]}
})}
const data=computed(()=>parkData(month.value))
const totals=computed(()=>metrics.map((_,j)=>data.value.reduce((s,r)=>s+r.values[j],0)/(j===3?data.value.length:1)))
const fmt=n=>n.toLocaleString('zh-CN',{maximumFractionDigits:2})
const scope=computed(()=> '2026 年 '+month.value+' 月 · '+region.value)
const domain=computed(()=>Math.max(0,tab.value-2))
const rows=computed(()=>data.value.flatMap(({p,values})=>{
 const j=domain.value
 const num=[11,values[1],values[2],100][j]
 return Array.from({length:num+1},(_,k)=>{
 const day=String(1+k%23).padStart(2,'0')
 const state=j===3?(k>=values[3]?'漏巡':k%17?'准时':'迟到'):k===num?states[j].at(-1):states[j][j===1?k%2:0]
 const cents=Math.round(values[0]*100)
 return {编号:['CG','WX','GJ','XL'][j]+month.value+'-'+(parks.indexOf(p)+1)+String(k+1).padStart(3,'0'),园区:p+'园区',事项:records[j][k%4],日期:'2026-'+String(month.value).padStart(2,'0')+'-'+day,状态:state,...(j===0?{金额:fmt(k===num?0:(Math.floor(cents/11)+(k<cents%11?1:0))/100)+' 元'}:{})}
 }).slice(0,j===3?100:num+1)
}).filter(r=>(filter.value==='全部'||r.状态===filter.value)&&Object.values(r).join(' ').includes(search.value.trim())))
const suggestions=['上个月各园区采购花了多少钱？','各园区还有多少未完成工单？','哪个园区未解除告警最多？','各园区巡逻完成率是多少？']
function goChat(){window.location.hash='智能问答'}
const busy=ref(false)
const context=ref(null)
async function ask(t){
 if(busy.value||!t.trim())return
 if(/采购|每平方米|每平米|明细|花了多少钱/.test(t)||context.value&&!/工单|告警|巡逻/.test(t)){
   busy.value=true
   const entry={t,list:[],scope:'采购 · 模拟平台',answer:'正在核对采购数据…'}
   chat.value.unshift(entry)
   q.value=''
   try{
    const response=await fetch('/api/v1/boss/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:t,context:context.value}),signal:AbortSignal.timeout(35000)})
    const res=await response.json()
    if(!response.ok)throw Error(res.code||response.status)
    Object.assign(chat.value[0],{answer:res.answer,report:res,scope:res.source||entry.scope})
    if(res.context)context.value=res.context
   }catch(e){chat.value[0].answer='查询失败，请检查月份和平台连接。'+e.message}
   finally{busy.value=false}
   return
 }
 context.value=null
 if(!t.trim())return
 const j=[/采购|支出|花了/,/工单|维修/,/告警|报警/,/巡逻|巡更/].findIndex(re=>re.test(t))
 const ps=parks.filter(p=>t.includes(p))
 const m=t.includes('上个月')?11:t.includes('本月')?12:Number(t.match(/(\\d+)月/)?.[1]||month.value)
 const subset=data.value.filter(r=>!ps.length||ps.includes(r.p)).sort((a,b)=>b.values[j]-a.values[j])
 const valid=j>=0&&m===month.value&&subset.length&& !/删除|修改|取消|人均|明细|平均|已完成|同比|环比|已解除|昨天|今天/.test(t)&&(!t.includes('园区')||ps.length||/各园区|全部园区|哪个园区|所有园区/.test(t))
 const list=valid?subset.map(r=>[r.p,r.values[j]]):[]
 const sum=list.reduce((s,r)=>s+r[1],0)/(j===3?list.length:1)
 chat.value.unshift({t,scope:scope.value,j,list,answer:valid?metrics[j]+(j===3?'平均为':'合计')+fmt(sum)+units[j]+(list.length>1?'，'+list[0][0]+'园区最高。':'。'):'请核对顶部园区和月份，或选择下方示例体验演示。'})
 q.value=''
}
function download(){
 const blob=new Blob(['\\ufeff'+[Object.keys(rows.value[0]),...rows.value.map(Object.values)].map(r=>r.map(v=>'"'+v+'"').join(',')).join('\\r\\n')],{type:'text/csv'})
 const a=document.createElement('a')
 a.href=URL.createObjectURL(blob);a.download=names[tab.value]+scope.value+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
</script>
<template>
<App v-if="tab===6"/>
<div v-else class="dash">
<button v-if="drawer" class="veil" @click="drawer=false"></button>
<nav :class="{show:drawer}">
<div class="brand"><img :src="logo">园知 <b>AI</b></div>
<a v-for="(name,i) in names" :key="name" :class="{activeNav:i===tab}" :href="'#'+name" @click="drawer=false"><component :is="icons[i]"/>{{i?name:'运营总览'}}</a>
<small>本地演示 · 示例数据</small>
</nav>
<div class="board">
<header><button class="mobile" @click="drawer=true"><Menu/></button><strong>{{tab?names[tab]:'运营总览'}}</strong><MapPin style="margin-left:auto"/><select aria-label="园区" v-model="region"><option>全部园区</option><option v-for="p in parks" :key="p" :value="p">{{p}}园区</option></select><select aria-label="月份" v-model="month"><option v-for="n in 12" :key="n" :value="n">2026 年 {{n}} 月</option></select></header>
<Report v-if="tab===7" :rows="data" :month="month" :region="region" :source="parkData"/><div v-else class="paper">
<section v-if="tab<=1" class="welcome">
<Campus class="art"/>
<a v-if="!tab" href="#企业报表" class="generate"><FileChartColumn/>生成报表</a><h1>{{tab?'想了解哪个园区？':'园区运营概览'}}</h1>
<p>采购问答读取模拟平台，按问题中的月份和园区查询。其他指标采用前端示例。</p>
<form @submit.prevent="ask(q);goChat()"><input v-model="q" maxlength="400" placeholder="问问园知，例如上个月武汉园区采购花了多少钱？" aria-label="经营提问"><button aria-label="发送" class="send" :disabled="busy||!q.trim()"><ArrowUp/></button></form>
</section>
<template v-if="!tab">
<div class="kpis"><a v-for="(name,j) in metrics" :key="name" :href="'#'+names[j+2]"><span :style="{color:colors[j]}"><component :is="icons[j+2]"/>{{name}}<ArrowUpRight/></span><strong>{{fmt(totals[j])}}</strong> {{units[j]}}</a></div>
<div class="split">
<section><h2>园区采购支出 <small>元</small></h2>
<div v-for="r in data" :key="r.p" class="bars">{{r.p}}园区 <div><i :style="{width:r.values[0]/1800+'%'}"></i></div>{{fmt(r.values[0])}}</div>
</section>
<section><h2>待处理事项</h2><a v-for="(s,i) in ['维修工单','设备告警','巡逻漏巡']" :key="s" :href="'#'+names[i+3]" @click="i===2&&(filter='漏巡')" class="task"><component :is="icons[i+3]" :style="{color:colors[i+1]}"/>{{s}}<b>{{i===2?Math.round(data.length*100-totals[3]):totals[i+1]}}</b><ChevronRight/></a></section>
</div>
<section><h2>园区运营明细</h2><div class="scroll"><table><thead><tr><th>园区</th><th v-for="m in metrics" :key="m">{{m}}</th></tr></thead><tbody><tr v-for="r in data" :key="r.p"><td>{{r.p}}园区</td><td v-for="(v,j) in r.values" :key="j">{{fmt(v)}} {{units[j]}}</td></tr></tbody></table></div></section>
</template>
<template v-else-if="tab===1">
<div class="chips"><button :disabled="busy" @click="ask('上个月武汉园区采购花了多少钱？')">上个月武汉园区采购花了多少钱？</button><button v-if="context" :disabled="busy" @click="ask('哪个园区每平方米花得最多？')">哪个园区每平方米花得最多？</button><button v-if="context" :disabled="busy" @click="context=null;chat=[]">新建问答</button><button v-for="(s,i) in suggestions" :key="s" @click="ask(i?s:s.replace('上个月','2026年'+month+'月'))">{{i?s:s.replace('上个月','2026年'+month+'月')}}</button></div>
<section v-for="(item,i) in chat" :key="i"><small>{{item.scope}}</small><h2>{{item.t}}</h2><p>{{item.answer}}</p>
<template v-if="item.report?.rows">
<small>{{item.report.start}} 至 {{item.report.end}} · {{item.report.scope}}</small>
<div class="scroll"><table><thead><tr><th>园区</th><th>实付金额（元）</th><th>笔数</th><th>面积（㎡）</th><th>人数</th><th>指标值（{{item.report.unit}}）</th></tr></thead>
<tbody><tr v-for="r in item.report.rows" :key="r.project_id"><td>{{r.project_name}}</td><td>{{r.amount}}</td><td>{{r.orders}}</td><td>{{r.area_m2}}</td><td>{{r.employees}}</td><td>{{r.value}}</td></tr></tbody></table></div>
<details v-if="item.report.orders.length"><summary style="cursor:pointer;color:#08765f;padding:14px 0">展开核对 {{item.report.orders.length}} 笔实付订单</summary>
<p v-for="o in item.report.orders" :key="o.id">#{{o.id}} · {{o.project_name}} · {{o.paid_on}} · {{o.items.map(x=>x.product+' × '+x.quantity).join('，')}} · {{o.amount_yuan}} 元</p></details>
</template><div v-for="[park,v] in item.list" :key="park" class="bars">{{park}}园区<div><i :style="{width:v/item.list[0][1]*100+'%',background:colors[item.j]}"></i></div>{{fmt(v)}} {{units[item.j]}}</div><a v-if="item.list.length" :href="'#'+names[item.j+2]">查看业务记录 <ChevronRight/></a></section>
</template>
<template v-else>
<section><h2>{{metrics[domain]}}　<strong :style="{color:colors[domain]}">{{fmt(totals[domain])}} {{units[domain]}}</strong></h2>
<div v-for="r in data" :key="r.p" class="bars">{{r.p}}园区<div><i :style="{width:r.values[domain]/Math.max(...data.map(d=>d.values[domain]))*100+'%',background:colors[domain]}"></i></div>{{fmt(r.values[domain])}} {{units[domain]}}</div>
</section>
<section><div class="filters"><h2>业务记录 · {{rows.length}}</h2><input placeholder="搜索编号、园区、事项" v-model="search"><select v-model="filter"><option value="全部">全部状态</option><option v-for="s in states[domain]" :key="s">{{s}}</option></select><button :disabled="!rows.length" @click="download"><Download/>导出</button></div>
<div class="scroll"><table><thead><tr><th v-for="k in Object.keys(rows[0]||{})" :key="k">{{k}}</th><th></th></tr></thead><tbody><tr v-for="r in rows" :key="r.编号"><td v-for="(v,k) in r" :key="k">{{v}}</td><td><button @click="selected=r">详情</button></td></tr></tbody></table></div><p v-if="!rows.length">暂无匹配记录</p></section>
</template>
</div></div>
<div class="veil" v-if="selected" @click.self="selected=null"><section class="sheet"><button style="float:right" aria-label="关闭" @click="selected=null"><X/></button><h2>记录详情</h2><p v-for="(v,k) in selected" :key="k">{{k}}　{{v}}</p></section></div>
</div>
</template>
<style scoped>
.dash{display:flex;height:100dvh;background:#f4f8f7}
nav{display:flex;flex-direction:column;width:218px;background:white;padding:0 16px;border-right:1px solid var(--line);flex:none}
nav a{padding:13px 18px;justify-content:start;gap:14px;border-radius:10px;margin:3px 0;color:#526660}
nav a:hover,.activeNav{background:#def4ec;color:#08765f;font-weight:600}
nav a:last-of-type{border-top:1px solid var(--line);margin-top:22px}
nav small{margin:auto 0 24px 14px}
.board{flex:1;min-width:0;overflow:auto}
header{position:sticky;top:0;z-index:1}
select,input{border:1px solid #dde7e3;border-radius:9px;padding:9px;background:white;color:#334e47;font:inherit;font-size:14px;min-width:0}
.paper{max-width:1260px;padding:26px 4%;margin:auto}
section,.kpis a{padding:22px;background:white;border:1px solid #e1ebe7;border-radius:16px;margin-bottom:18px}
.welcome{position:relative;background:linear-gradient(110deg,#e1f6ed,#f4fffb);padding:28px 32px;overflow:hidden}
.art{position:absolute;width:40%;height:96%;right:0;bottom:0}
h1{font-size:29px}
p,small{color:#657a75;font-size:14px;margin:9px 0 16px}
form{display:flex;width:61%;padding:7px;background:white;border:1px solid #a4d9c6;border-radius:14px;position:relative}
form input{flex:1;border:none;font-size:15px}
.kpis,.split{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.kpis a{display:block;color:#687b77;font-size:13px;padding:18px}
.kpis a:hover{border-color:#8bcab8}
.kpis span,.filters,.chips{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.kpis span{font-size:14px;font-weight:600}
.kpis span svg:last-child{margin-left:auto}
.kpis strong{display:inline-block;margin-top:14px;font-size:clamp(19px,1.9vw,30px);color:#183b32}
.split{grid-template-columns:1.6fr 1fr}
h2{margin:0 0 15px}
.bars,.task{display:flex;gap:12px;align-items:center;font-size:14px;margin:16px 0 0;font-variant-numeric:tabular-nums}
.bars div{flex:1;background:#eef5f2;border-radius:7px}
.bars i{height:10px;display:block;background:linear-gradient(90deg,#079677,#56d1ae);border-radius:6px}
.task{height:48px;border-bottom:1px solid var(--line)}
.task b{margin-left:auto}
.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;text-align:left}
th,td{padding:13px;border-bottom:1px solid #edf2ef}
th{background:#f5f9f7;font-weight:500;color:#607771}
.filters{margin-bottom:18px}.filters h2{margin:0 auto 0 0}
.filters button,td button,section a{color:#08765f}
.chips{margin-bottom:20px}
.chips button{background:white;padding:10px;border-radius:10px;font-size:13px;border:1px solid var(--line)}
section a{margin-top:18px}
.veil{position:fixed;inset:0;background:#09251e55;z-index:3;display:grid;place-items:center}
.sheet{width:min(90vw,420px)}
@media(max-width:1000px){.kpis{grid-template-columns:1fr 1fr}.split{grid-template-columns:1fr}}
@media(max-width:900px){nav{position:fixed;inset:0 auto 0 0;z-index:4;display:none}nav.show{display:flex}}
@media(max-width:680px){.art,header strong,header>svg{display:none}form{width:100%}.welcome,section,.kpis a{padding:14px}.kpis{gap:8px;margin-bottom:12px}.kpis span svg:last-child{display:none}.bars{font-size:12px}.filters input{width:100%}header select{font-size:12px}h1{font-size:24px}.paper{padding:15px}}
.generate{position:relative;z-index:1;background:#08765f;color:white!important;border-radius:9px;padding:10px 16px;margin-bottom:13px}.generate:hover{background:#045641}@media print{nav,header{display:none}.dash,.board{display:block;height:auto;overflow:visible;background:white}}</style>


