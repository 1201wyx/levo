<template>
  <div class="grid grid-cols-1 md:grid-cols-2 gap-10 items-start min-h-[70vh]">
    <div class="space-y-8">
        <div class="inline-flex items-center px-4 py-2 bg-amber-500/10 border border-amber-500/20 rounded-full text-amber-700 text-sm font-bold tracking-wide animate-pulse">
          <span class="mr-2">✨</span> 情感驱动 · 音乐重塑
        </div>
        <h1 class="text-5xl md:text-7xl font-black text-amber-950 leading-tight tracking-tighter">
          用您的 <span class="text-amber-500">情感</span><br />
          谱写 <span class="bg-gradient-to-r from-amber-500 to-orange-500 bg-clip-text text-transparent">音乐</span>
        </h1>
        <p class="text-xl text-amber-800/80 max-w-lg leading-relaxed font-medium">
          基于 LeVo 大语言模型的音乐生成系统。输入您的心情提示词，我们将通过情感分析为您创作专属的人声与伴奏双轨音频。
        </p>
        <div class="grid grid-cols-2 gap-4 pt-4 max-w-lg">
          <router-link 
            to="/generate" 
            class="px-6 py-4 bg-amber-500 hover:bg-amber-600 text-white rounded-2xl font-black text-base shadow-xl shadow-amber-200 transition-all hover:scale-[1.02] active:scale-[0.98] flex items-center justify-center"
          >
            立即开始创作
          </router-link>
          <router-link 
            to="/emotion" 
            class="px-6 py-4 bg-white hover:bg-amber-50 text-amber-700 border border-amber-200 rounded-2xl font-black text-base transition-all hover:scale-[1.02] active:scale-[0.98] shadow-sm flex items-center justify-center"
          >
            音乐情感识别
          </router-link>
          <router-link 
            to="/profile" 
            class="px-6 py-4 bg-white hover:bg-amber-50 text-amber-700 border border-amber-200 rounded-2xl font-black text-base transition-all hover:scale-[1.02] active:scale-[0.98] shadow-sm flex items-center justify-center"
          >
            查看心情画像
          </router-link>
          <router-link 
            to="/history" 
            class="px-6 py-4 bg-white hover:bg-amber-50 text-amber-700 border border-amber-200 rounded-2xl font-black text-base transition-all hover:scale-[1.02] active:scale-[0.98] shadow-sm flex items-center justify-center"
          >
            查看历史记录
          </router-link>
        </div>
    </div>

    <div class="relative">
      <div class="aspect-square bg-gradient-to-tr from-amber-400/20 to-orange-400/20 rounded-full blur-3xl absolute -inset-6 animate-pulse"></div>
      <div class="relative">
        <GemmaAdvisor
          placeholder="可以问：如何把提示词写得更具体？如何表达摇滚/中国风？如何控制情绪？"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import GemmaAdvisor from '../components/GemmaAdvisor.vue'
</script>
