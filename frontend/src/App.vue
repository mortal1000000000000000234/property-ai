<script setup>
import {ref,computed,onMounted,nextTick} from 'vue'
import {PanelLeft,Plus,Search,Trash2,ArrowUp,ArrowUpRight,ShoppingBag,ClipboardList,
  ShieldCheck,RadioTower,RefreshCw,ChevronRight,BookOpen, CircleHelp,Copy,Check,
  CheckCircle2, CircleAlert, X, SquarePen,Braces,LoaderCircle,History,
  Sparkles, Menu, ChevronDown, Building2, Clock3, ChartNoAxesCombined, ListFilter, Laptop} from 'lucide-vue-next'
import Campus from './Campus.vue'
import logo from './logo.svg'
import {examples,describe,errorText} from './labels.js'
const icons=[ShoppingBag,ClipboardList,RadioTower,ShieldCheck]
const group=ref(0), collapsed=ref(false),drawer=ref(false),searching=ref(false),search=ref('')
const question=ref(''), box=ref(), queryBox=ref(), modal=ref(), confirmClear=ref(false)
const selected=ref(null),pending=ref(false),err=ref(''),copied=ref(false),raw=ref(false)
const health=ref(null), checking=ref(false)
const storageKey='park.intent.v1'
function load(){
 try {const items=JSON.parse(sessionStorage.getItem(storageKey)||'[]');return Array.isArray(items)?items.filter(v=>v?.data?.status&&typeof v.question==='string'):[]} catch{return []}
}
const history=ref(load())
function save(){try{sessionStorage.setItem(storageKey,JSON.stringify(history.value))}catch{}}
const records=computed(()=>history.value.filter(h=>h.question.includes(search.value.trim())))
const result=computed(()=>selected.value?.data)
const fields=computed(()=>describe(result.value))
const resultTitles={ready:'解析完成',clarify:'需要补充信息',unsupported:'暂不支持'}
const readable=computed(()=>JSON.stringify(result.value,null,2))
const linkStatus=computed(()=>checking.value?'检测中':!health.value?'服务未连接':!health.value.key_configured?'模型未配置':!health.value.connected?'平台未连接':'平台已连接')
const linked=computed(()=>health.value?.key_configured&&health.value?.connected)
const inResult=computed(()=>!!selected.value||pending.value||!!err.value)
const hasText=computed(()=>!!question.value.trim())
const model=computed(()=>health.value?.model==='deepseek-flash'?'DeepSeek Flash':health.value?.model||'DeepSeek')
const area=ref()
function scrollTop(){if(area.value)area.value.scrollTop=0}
async function refresh(){
 if(checking.value)return
 checking.value=true
 try{
  const h=await fetch('/health',{signal:AbortSignal.timeout(6000)})
  if(!h.ok)throw Error()
  health.value=await h.json()
  const p=await fetch('/api/v1/platform/check',{signal:AbortSignal.timeout(6500)})
  if(p.ok)health.value={...health.value,...await p.json()}
 }catch{health.value=null}
 finally{checking.value=false}
}
onMounted(refresh)
function setText(text=''){
 if(pending.value)return
 selected.value=null;err.value='';question.value=text;drawer.value=false
 nextTick(()=>{scrollTop();box.value?.focus()})
}
function choose(h){
 if(pending.value)return
 question.value=h.question;selected.value=h;err.value='';drawer.value=false;raw.value=false;copied.value=false
 nextTick(scrollTop)
}
function forget(id){
 history.value=history.value.filter(h=>h.data.request_id!==id);save()
 if(selected.value?.data.request_id===id)setText()
}
function toggleSearch(){
 searching.value=!searching.value;search.value=''
 nextTick(()=>queryBox.value?.focus())
}
async function submit(){
 const text=question.value.trim()
 if(!text||pending.value)return
 selected.value=null;pending.value=true;err.value='';raw.value=false;copied.value=false
 nextTick(scrollTop)
 try{
  const res=await fetch('/api/v1/intent/parse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:text}),signal:AbortSignal.timeout(35000)})
  const data=await res.json()
  if(!res.ok||!resultTitles[data.status]){err.value=errorText(data.code,res.status);return}
  const h={question:text,data,created:Date.now()}
  selected.value=h;history.value=[h,...history.value].slice(0,30);save()
  search.value=''
 }catch(e){err.value=e.name==='TimeoutError'?'等待响应超时，请稍后重试。':'无法连接 AI 服务，请检查本机 8000 端口。'}
 finally{pending.value=false;if(err.value)refresh()}
}
function keydown(e){
 if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();submit()}
}
function dialog(clear=false){confirmClear.value=clear;modal.value.showModal()}
function clearAll(){history.value=[];save();search.value='';modal.value.close();setText()}
async function copy(){
 try{await navigator.clipboard.writeText(readable.value);copied.value=true;setTimeout(()=>copied.value=false,1600)}
 catch{raw.value=true;await nextTick();const range=document.createRange();range.selectNodeContents(document.querySelector('pre'));window.getSelection().removeAllRanges();window.getSelection().addRange(range)}
}
</script>

<template>
<div class="workspace" :class="{collapsed,drawer}" @keydown.esc="drawer=false">
<button class="shade" aria-label="收起菜单" @click="drawer=false"></button>
<aside>
 <div class="brand"><img :src="logo" alt="">园知 <b>AI</b>
  <button class="icon mobile" aria-label="关闭菜单" @click="drawer=false"><X/></button>
 </div>
 <button class="new" :disabled="pending" @click="setText()"><Plus/>新建解析</button><a href="#首页" style="margin-top:14px">返回运营总览</a>
 <div class="aside-label"><History/>解析历史
  <button class="icon" @click="toggleSearch" aria-label="搜索历史" title="搜索历史"><Search v-if="!searching"/><X v-else/></button>
 </div>
 <input v-if="searching" class="search" type="search" aria-label="搜索问题" v-model="search" placeholder="搜索问题" ref="queryBox">
 <div class="entries">
  <div v-for="h in records" :key="h.data.request_id" class="entry" :class="{chosen:selected===h||selected?.data.request_id===h.data.request_id}">
   <button :disabled="pending" :title="h.question" @click="choose(h)">{{h.question}}</button>
   <button class="icon" :disabled="pending" @click="forget(h.data.request_id)" aria-label="删除此记录"><X/></button>
  </div>
  <div class="nohistory" v-if="!records.length">{{history.length?'没有匹配的记录':'暂无解析记录'}}</div>
 </div>
 <button class="footlink" v-if="history.length" :disabled="pending" @click="dialog(true)"><Trash2/>清空历史</button>
 <button class="footlink" @click="dialog()"><CircleHelp/>使用帮助</button>
 <div class="local"><span><Laptop/></span><div>本地工作区<small>模拟环境</small></div></div>
</aside>
<div class="main">
 <header>
  <button class="icon desktop" title="切换侧栏" aria-label="切换侧栏" @click="collapsed=!collapsed"><PanelLeft/></button>
  <button class="icon mobile" aria-label="打开菜单" @click="drawer=true"><Menu/></button>
  <span class="sep"></span><strong>意图解析</strong>
  <button class="connection" @click="refresh" :title="(health?.project_count||0)+' 个园区，点击重新检测'"><i :class="{online:linked}"></i>{{linkStatus}}</button>
  <span class="sep"></span><a aria-label="接口文档" href="/docs" target="_blank" rel="noopener"><BookOpen/>接口文档<ArrowUpRight/></a>
 </header>
 <main ref="area">
 <div v-if="!inResult" class="start">
  <section class="hero">
   <div><h1>你好，我是<span>园知</span><Sparkles/></h1>
   <p>用自然语言提问，识别园区业务意图与关键参数。</p></div>
   <Campus class="campus"/>
  </section>
  <form class="input" @submit.prevent="submit">
    <textarea ref="box" v-model="question" maxlength="400" rows="3" placeholder="输入你想了解的园区问题…" aria-label="园区问题" @keydown="keydown"></textarea>
    <div class="tools">
     <span class="model"><Sparkles/>{{model}}</span>
     <span class="counter">{{question.length}} / 400</span>
     <button type="submit" class="send" aria-label="发送解析" title="发送解析 (Enter)" :disabled="!hasText"><ArrowUp/></button>
    </div>
  </form>
  <div class="suggest"><h2>试试这样问</h2><button @click="group=(group+1)%examples.length"><RefreshCw/>换一批</button></div>
  <div class="cards">
   <button v-for="([title,text],idx) in examples[group]" :key="title" @click="setText(text)" :class="'card theme'+idx">
   <div class="card-title"><span><component :is="icons[idx]"/></span>{{title}}<ArrowUpRight/></div>
   <div class="example">{{text}}</div>
   </button>
  </div>
 </div>
 <div v-else class="results">
  <div class="result-top"><h2>解析详情</h2><button @click="setText()" :disabled="pending"><Plus/>新建解析</button><a href="#首页" style="margin-top:14px">返回运营总览</a></div>
  <section class="question"><div>{{question}}</div><button class="icon" @click="setText(question)" :disabled="pending" aria-label="重新编辑问题" title="重新编辑"><SquarePen/></button></section>
  <section v-if="pending" class="response busy" role="status"><LoaderCircle/>正在识别意图和提取参数…</section>
  <section v-else-if="err" class="response error" role="alert">
    <h2><CircleAlert/>解析未完成</h2><p>{{err}}</p><button class="action" @click="submit">重试</button>
  </section>
  <section v-else-if="result" class="response" :class="result.status">
   <div class="badge"><CheckCircle2 v-if="result.status==='ready'"/><CircleAlert v-else/>{{resultTitles[result.status]}}</div>
   <h2>{{fields.title}}</h2>
   <p v-if="result.message">{{result.message}}</p>
   <p v-else>已提取以下查询条件，尚未查询业务数据。</p>
   <div class="params" v-if="result.status!=='unsupported' && result.intent!=='clarify'">
    <div v-for="([label,value],i) in fields.items" :key="label">
    <span><component :is="[Building2,Clock3,ChartNoAxesCombined,ListFilter][i]"/>{{label}}</span><b>{{value}}</b>
    </div>
   </div>
   <button class="action" @click="setText(question)">{{result.status==='clarify'?'补充原问题':'编辑问题'}}<ChevronRight/></button>
   <div class="rawbar">
    <button @click="raw=!raw" :aria-expanded="raw"><Braces/>解析 JSON<ChevronDown :class="{up:raw}"/></button>
    <button @click="copy"><Check v-if="copied"/><Copy v-else/>{{copied?'已复制':'复制 JSON'}}</button>
   </div>
   <pre v-if="raw">{{readable}}</pre>
  </section>
 </div>
 <footer>当前仅解析意图，不查询业务数据。问题会发送至 DeepSeek，请勿输入敏感信息。</footer>
 </main>
</div>
<dialog ref="modal">
 <div class="dialog-head"><h2>{{confirmClear?'清空解析历史？':'使用帮助'}}</h2><button aria-label="关闭" class="icon" @click="modal.close()"><X/></button></div>
 <template v-if="confirmClear"><p>本标签页中的解析记录将被删除，无法恢复。</p><button class="action" @click="clearAll">确认清空</button></template>
 <template v-else>
 <p>输入园区、时间和想查的指标，例如“上个月武汉园区采购花了多少钱？”也可以指定全部园区。</p>
 <p>点击示例只填入文本。按 Enter 发送，Shift + Enter 换行。每次发送独立解析，可能产生 API 费用。</p>
 <p>如果提示缺少信息，请点“补充原问题”，写完整后重新提交。当前只展示提取出的参数。</p>
 <p>本标签页最多保留 30 条记录，关闭标签页后清除。点击顶部连接状态可重新检查平台。</p>
 </template>
</dialog>
</div>
</template>


