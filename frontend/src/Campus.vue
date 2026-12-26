<script setup>
const trees = [[83,121],[104,105],[336,119],[365,136],[298,159],[112,166],[139,181],[189,199],[252,189],[392,128],[380,118],[279,76],[103,142],[156,174]]
const buildings = [
  [200,86,68,52,45],[278,118,79,53,56],[218,153,63,43,105],[143,141,61,42,40],[287,161,53,37,29]
]
</script>
<template>
<svg viewBox="0 -15 470 242" fill="none" aria-hidden="true">
 <defs>
  <linearGradient id="l" x2="0.35" y2="1"><stop stop-color="#fbfffe"/><stop offset="1" stop-color="#b3e7db"/></linearGradient>
  <linearGradient id="r" x2="0.2" y2="1"><stop stop-color="#94e3cf"/><stop offset="1" stop-color="#4abda6"/></linearGradient>
  <linearGradient id="pin" x2="0.65" y2="1"><stop stop-color="#3ed2a4"/><stop offset="1" stop-color="#00816c"/></linearGradient>
  <radialGradient id="fade"><stop stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient>
  <mask id="fading"><ellipse cx="236" cy="123" rx="237" ry="102" fill="url(#fade)"/></mask>
  <pattern id="grid" width="72" height="36" patternUnits="userSpaceOnUse"><path d="M0 18 36 0 72 18 36 36Z" stroke="#75bda9" stroke-width="1"/></pattern>
  <g id="tree"><path d="M0 0l12 5" stroke="#72bda5" opacity=".3" stroke-width="5" stroke-linecap="round"/><path d="M0 1v-14" stroke="#348d76" stroke-width="2"/><ellipse cy="-11" rx="6" ry="9" fill="url(#pin)"/><ellipse cx="-2" cy="-14" rx="3" ry="5" fill="#bcf4bd" opacity=".65"/></g>
 </defs>
 <g mask="url(#fading)"><rect width="470" height="222" fill="url(#grid)" opacity=".42"/>
 <path d="m28 116 100 50 75 37 224-112M44 60l318 159M160 16l302 151M19 159l239-120" stroke="white" stroke-width="10"/>
 <path d="m28 116 100 50 75 37 224-112M44 60l318 159M160 16l302 151M19 159l239-120" stroke="#3ca696" stroke-dasharray="4 5"/>
 </g>
 <path d="M67 136 233 53l161 81-164 82Z" fill="#60baa0" opacity=".16"/>
 <path d="M67 126 233 43l161 81v6l-164 82-163-80Z" fill="#96d9c4"/>
 <path d="M67 126 233 43l161 81-164 82Z" fill="#d5f3e7" stroke="#fff" stroke-width="3"/>
 <path d="m145 165 164-82m-200 64 165-82m-71 128 165-82M92 114l162 81M151 84l162 81M204 58l164 82" stroke="white" stroke-width="6"/>
 <path d="m105 126 36-18 41 20-36 19zM304 100l18-9 44 22-18 9zM235 187l33-16 11 6-32 16z" fill="#9ae5b7"/>
 <g v-for="([x,y,w,d,h],idx) in buildings" :key="x" :transform="'translate('+x+','+y+')'">
  <path :d="'M0 0 l'+d+' '+(-d/2)+' 23 10 '+(-d)+' '+(d/2)+'Z'" fill="#409f85" opacity=".22"/>
  <g transform="skewY(26.565)">
   <rect :x="-w" :y="-h" :width="w" :height="h" fill="url(#l)"/>
   <g v-for="n in Math.floor((h-4)/10)" :key="n">
    <rect :x="4-w" :y="n*10-h-5" :width="w-8" height="5" :fill="idx===2?'#48b599':'#7dc5b6'"/>
   </g>
   <path v-for="v in 5" :key="v" :d="'M'+(-w*v/6)+' 0v-'+h" stroke="#e7faf4" stroke-width="2"/>
  </g>
  <g transform="skewY(-26.565)">
   <rect :y="-h" :width="d" :height="h" fill="url(#r)"/>
   <rect v-for="n in Math.floor((h-4)/10)" :key="n" x="3" :y="n*10-h-5" :width="d-6" height="5" fill="#138e80" opacity=".73"/>
   <path v-for="v in 4" :key="v" :d="'M'+(d*v/5)+' 0v-'+h" stroke="#9ee5d5" stroke-width="1.6"/>
  </g>
  <g :transform="'translate(0,'+(-h)+') matrix(-1 -.5 1 -.5 0 0)'">
   <rect :width="w" :height="d" fill="#fcfffe"/>
   <rect x="4" y="4" :width="w-8" :height="d-8" fill="#d5f5e9" stroke="#9dd8cc" />
   <rect x="13" y="10" :width="w-26" :height="d-20" fill="#a3dbcf"/>
   <rect x="17" y="14" :width="w-26" :height="d-20" fill="#fbfffc"/>
  </g>
 </g>
 <use v-for="([x,y],i) in trees" :key="i" href="#tree" :transform="'translate('+x+','+y+') scale('+(i%2?1:0.76)+')'"/>
 <g transform="translate(309 26)">
 <path d="M0 42v40" stroke="#119477" stroke-width="1.6" stroke-dasharray="3 3"/>
 <ellipse cy="83" rx="9" ry="4" fill="#46bd92" stroke="white" stroke-width="2"/>
 <path d="M0 45C-5 39-19 25-19 14a19 19 0 1 1 38 0C19 25 5 39 0 45Z" fill="url(#pin)" stroke="white" stroke-width="3"/>
 <circle cy="14" r="7" fill="white"/>
 </g>
 <path d="M86 59q8 0 8-9 0 9 8 9-8 0-8 9 0-9-8-9M366 75q6 0 6-7 0 7 6 7-6 0-6 7 0-7-6-7" fill="#68ceab"/>
</svg>
</template>

