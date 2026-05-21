<template>
  <div class="max-w-6xl mx-auto space-y-8 pb-24 text-amber-900">
    <header class="bg-white rounded-3xl border border-amber-100 shadow-xl p-8">
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h2 class="text-2xl font-black text-amber-950 tracking-tight">管理员控制台</h2>
          <p class="mt-1 text-sm text-amber-600 font-medium">用户管理 · 公告管理 · 异常事件 · 资源管理</p>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          <button type="button" @click="activeTab = 'users'" :class="tabClass(activeTab === 'users')">用户</button>
          <button type="button" @click="activeTab = 'announcements'" :class="tabClass(activeTab === 'announcements')">公告</button>
          <button type="button" @click="activeTab = 'events'" :class="tabClass(activeTab === 'events')">异常</button>
          <button type="button" @click="activeTab = 'assets'" :class="tabClass(activeTab === 'assets')">资源</button>
          <button type="button" @click="activeTab = 'models'" :class="tabClass(activeTab === 'models')">模型</button>
          <button type="button" @click="refresh" :disabled="loading" class="px-4 py-2.5 rounded-xl text-sm font-bold bg-amber-100 text-amber-800 border border-amber-200 hover:bg-amber-200 transition-all disabled:opacity-50">
            <span v-if="loading">刷新中...</span>
            <span v-else>刷新</span>
          </button>
        </div>
      </div>
    </header>

    <div v-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-xl text-sm font-medium">
      {{ error }}
    </div>

    <section v-if="activeTab === 'users'" class="bg-white rounded-3xl border border-amber-100 shadow-lg overflow-hidden">
      <div class="overflow-x-auto">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">用户名</th>
              <th class="px-6 py-4 font-black">邮箱</th>
              <th class="px-6 py-4 font-black">管理员</th>
              <th class="px-6 py-4 font-black">状态</th>
              <th class="px-6 py-4 font-black">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4 font-semibold text-amber-900">{{ u.id }}</td>
              <td class="px-6 py-4 text-amber-900">{{ u.username }}</td>
              <td class="px-6 py-4 text-amber-700">{{ u.email }}</td>
              <td class="px-6 py-4">
                <span v-if="u.is_admin" class="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">是</span>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100">否</span>
              </td>
              <td class="px-6 py-4">
                <span v-if="u.is_active" class="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100">正常</span>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100">已封禁</span>
              </td>
              <td class="px-6 py-4">
                <button
                  type="button"
                  v-if="u.is_active"
                  @click.stop.prevent="deactivateUser(u)"
                  :disabled="actionLoadingId === u.id"
                  class="px-4 py-2 rounded-xl text-xs font-bold text-white bg-red-600 hover:bg-red-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <span v-if="actionLoadingId === u.id">处理中...</span>
                  <span v-else>封禁</span>
                </button>
                <button
                  type="button"
                  v-else
                  @click.stop.prevent="activateUser(u)"
                  :disabled="actionLoadingId === u.id"
                  class="px-4 py-2 rounded-xl text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <span v-if="actionLoadingId === u.id">处理中...</span>
                  <span v-else>解封</span>
                </button>
              </td>
            </tr>
            <tr v-if="!users.length && !loading">
              <td colspan="6" class="px-6 py-10 text-center text-amber-500 font-medium">暂无数据</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between px-6 py-4 bg-amber-50/40">
        <div class="text-xs text-amber-700 font-medium">
          总数：{{ total }}，当前：{{ Math.min(skip + 1, total) }} - {{ Math.min(skip + limit, total) }}
        </div>
        <div class="flex items-center gap-2">
          <button type="button" @click="prevPage" :disabled="skip <= 0 || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">
            上一页
          </button>
          <button type="button" @click="nextPage" :disabled="skip + limit >= total || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">
            下一页
          </button>
        </div>
      </div>
    </section>

    <section v-else-if="activeTab === 'announcements'" class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <h3 class="text-lg font-black text-amber-950 tracking-tight">公告管理</h3>
      <form class="grid grid-cols-1 md:grid-cols-2 gap-4" @submit.prevent="saveAnnouncement">
        <div class="md:col-span-2">
          <label class="block text-sm font-semibold text-amber-800 mb-1">标题</label>
          <input v-model="announcementForm.title" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
        </div>
        <div class="md:col-span-2">
          <label class="block text-sm font-semibold text-amber-800 mb-1">内容</label>
          <textarea v-model="announcementForm.content" rows="4" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm"></textarea>
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">级别</label>
          <select v-model="announcementForm.level" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm">
            <option value="info">info</option>
            <option value="success">success</option>
            <option value="warning">warning</option>
            <option value="error">error</option>
          </select>
        </div>
        <div class="flex items-center gap-4">
          <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
            <input v-model="announcementForm.pinned" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            置顶
          </label>
          <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
            <input v-model="announcementForm.is_active" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            启用
          </label>
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">开始时间（可选）</label>
          <input v-model="announcementForm.start_at" type="datetime-local" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">结束时间（可选）</label>
          <input v-model="announcementForm.end_at" type="datetime-local" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
        </div>
        <div class="md:col-span-2 flex items-center gap-2">
          <button type="submit" :disabled="loading" class="px-4 py-3 rounded-xl text-sm font-bold text-white bg-amber-500 hover:bg-amber-600 shadow-lg shadow-amber-200 transition-all disabled:opacity-50">
            {{ announcementForm.id ? '保存修改' : '发布公告' }}
          </button>
          <button type="button" @click="resetAnnouncementForm" class="px-4 py-3 rounded-xl text-sm font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">
            清空
          </button>
        </div>
      </form>

      <div class="overflow-x-auto border border-amber-100 rounded-2xl">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">标题</th>
              <th class="px-6 py-4 font-black">级别</th>
              <th class="px-6 py-4 font-black">状态</th>
              <th class="px-6 py-4 font-black">时间</th>
              <th class="px-6 py-4 font-black">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in announcements" :key="a.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4 font-semibold text-amber-900">{{ a.id }}</td>
              <td class="px-6 py-4 text-amber-900">
                <div class="flex items-center gap-2 flex-wrap">
                  <span v-if="a.pinned" class="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">置顶</span>
                  <span class="font-black">{{ a.title }}</span>
                </div>
              </td>
              <td class="px-6 py-4">
                <span :class="levelPill(a.level)">{{ a.level }}</span>
              </td>
              <td class="px-6 py-4">
                <span v-if="a.is_active" class="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100">启用</span>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100">停用</span>
              </td>
              <td class="px-6 py-4 text-amber-700">{{ formatDate(a.created_at) }}</td>
              <td class="px-6 py-4 flex items-center gap-2 flex-wrap">
                <button type="button" @click="editAnnouncement(a)" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">编辑</button>
                <button type="button" @click="deleteAnnouncement(a)" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-red-600 hover:bg-red-700">删除</button>
              </td>
            </tr>
            <tr v-if="!announcements.length && !loading">
              <td colspan="6" class="px-6 py-10 text-center text-amber-500 font-medium">暂无公告</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else-if="activeTab === 'events'" class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <h3 class="text-lg font-black text-amber-950 tracking-tight">异常事件</h3>
        <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
          <input v-model="unresolvedOnly" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
          仅显示未处理
        </label>
      </div>
      <section class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="bg-amber-50/50 rounded-2xl border border-amber-100 p-5">
          <div class="text-xs font-black text-amber-700">事件数</div>
          <div class="mt-2 text-2xl font-black text-amber-950">{{ eventSummary.total }}</div>
          <div class="mt-1 text-xs text-amber-600">当前筛选范围</div>
        </div>
        <div class="bg-amber-50/50 rounded-2xl border border-amber-100 p-5">
          <div class="text-xs font-black text-amber-700">未处理</div>
          <div class="mt-2 text-2xl font-black text-amber-950">{{ eventSummary.unresolved }}</div>
          <div class="mt-1 text-xs text-amber-600">is_resolved=false</div>
        </div>
        <div class="bg-amber-50/50 rounded-2xl border border-amber-100 p-5">
          <div class="text-xs font-black text-amber-700">近24h</div>
          <div class="mt-2 text-2xl font-black text-amber-950">{{ eventSummary.last24h }}</div>
          <div class="mt-1 text-xs text-amber-600">按 created_at 统计</div>
        </div>
        <div class="bg-amber-50/50 rounded-2xl border border-amber-100 p-5">
          <div class="text-xs font-black text-amber-700">超时</div>
          <div class="mt-2 text-2xl font-black text-amber-950">{{ eventSummary.timeouts }}</div>
          <div class="mt-1 text-xs text-amber-600">timeout/timed out</div>
        </div>
      </section>
      <section class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="bg-amber-50/40 rounded-2xl border border-amber-100 p-5">
          <div class="text-sm font-black text-amber-900">远端生成失败 Top</div>
          <div v-if="eventSummary.remoteFailures.length" class="mt-3 space-y-2">
            <div v-for="(r, idx) in eventSummary.remoteFailures" :key="idx" class="flex items-center justify-between gap-3 text-xs">
              <div class="text-amber-900 font-semibold line-clamp-1">{{ r.name }}</div>
              <div class="text-amber-700 font-bold">{{ r.count }}</div>
            </div>
          </div>
          <div v-else class="mt-3 text-xs text-amber-700">暂无</div>
        </div>
        <div class="bg-amber-50/40 rounded-2xl border border-amber-100 p-5">
          <div class="text-sm font-black text-amber-900">来源 Top</div>
          <div v-if="eventSummary.topSources.length" class="mt-3 space-y-2">
            <div v-for="(r, idx) in eventSummary.topSources" :key="idx" class="flex items-center justify-between gap-3 text-xs">
              <div class="text-amber-900 font-semibold line-clamp-1">{{ r.name }}</div>
              <div class="text-amber-700 font-bold">{{ r.count }}</div>
            </div>
          </div>
          <div v-else class="mt-3 text-xs text-amber-700">暂无</div>
        </div>
      </section>
      <div class="overflow-x-auto border border-amber-100 rounded-2xl">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">级别</th>
              <th class="px-6 py-4 font-black">来源</th>
              <th class="px-6 py-4 font-black">消息</th>
              <th class="px-6 py-4 font-black">时间</th>
              <th class="px-6 py-4 font-black">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in events" :key="e.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4 font-semibold text-amber-900">{{ e.id }}</td>
              <td class="px-6 py-4"><span :class="levelPill(e.level)">{{ e.level }}</span></td>
              <td class="px-6 py-4 text-amber-900 font-semibold">{{ e.source }}</td>
              <td class="px-6 py-4 text-amber-800 max-w-[520px]">
                <div class="line-clamp-2">{{ e.message }}</div>
              </td>
              <td class="px-6 py-4 text-amber-700">{{ formatDate(e.created_at) }}</td>
              <td class="px-6 py-4">
                <button type="button" v-if="!e.is_resolved" @click.stop.prevent="resolveEvent(e)" :disabled="actionLoadingId === e.id" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50">
                  <span v-if="actionLoadingId === e.id">处理中...</span>
                  <span v-else>标记已处理</span>
                </button>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100">已处理</span>
              </td>
            </tr>
            <tr v-if="!events.length && !loading">
              <td colspan="6" class="px-6 py-10 text-center text-amber-500 font-medium">暂无事件</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else-if="activeTab === 'models'" class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <h3 class="text-lg font-black text-amber-950 tracking-tight">AI 模型管理</h3>
        <select v-model="modelTypeFilter" class="appearance-none rounded-xl px-4 py-2 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm">
          <option value="">全部类型</option>
          <option value="generation">生成模型 (Generation)</option>
          <option value="recognition">识别模型 (Recognition)</option>
        </select>
      </div>

      <form class="grid grid-cols-1 md:grid-cols-2 gap-4" @submit.prevent="saveModel">
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">模型名称</label>
          <input v-model="modelForm.model_name" required class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="例如: Levo Music Gen" />
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">模型类型</label>
          <select v-model="modelForm.model_type" required class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm">
            <option value="generation">生成模型</option>
            <option value="recognition">识别模型</option>
          </select>
        </div>
        <div class="md:col-span-2">
          <label class="block text-sm font-semibold text-amber-800 mb-1">API 代理地址 (可选)</label>
          <input v-model="modelForm.api_url" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="例如: http://127.0.0.1:6006/generate_music" />
        </div>
        <div class="md:col-span-2">
          <label class="block text-sm font-semibold text-amber-800 mb-1">描述 (可选)</label>
          <textarea v-model="modelForm.description" rows="2" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm"></textarea>
        </div>
        <div class="md:col-span-2 flex items-center gap-6">
          <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
            <input v-model="modelForm.is_active" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            启用 (Active)
          </label>
          <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
            <input v-model="modelForm.is_default" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            设为默认 (Default)
          </label>
        </div>
        <div class="md:col-span-2 flex items-center gap-2 mt-2">
          <button type="submit" :disabled="loading" class="px-4 py-3 rounded-xl text-sm font-bold text-white bg-amber-500 hover:bg-amber-600 shadow-lg shadow-amber-200 transition-all disabled:opacity-50">
            {{ modelForm.id ? '保存修改' : '添加模型' }}
          </button>
          <button type="button" @click="resetModelForm" class="px-4 py-3 rounded-xl text-sm font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">
            清空
          </button>
        </div>
      </form>

      <div class="overflow-x-auto border border-amber-100 rounded-2xl mt-6">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">模型名称</th>
              <th class="px-6 py-4 font-black">类型</th>
              <th class="px-6 py-4 font-black">状态</th>
              <th class="px-6 py-4 font-black">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in models" :key="m.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4 font-semibold text-amber-900">{{ m.id }}</td>
              <td class="px-6 py-4 text-amber-900">
                <div class="flex items-center gap-2 flex-wrap">
                  <span v-if="m.is_default" class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">默认</span>
                  <span class="font-black">{{ m.model_name }}</span>
                </div>
              </td>
              <td class="px-6 py-4">
                <span class="text-amber-800 font-medium">{{ m.model_type === 'generation' ? '生成' : '识别' }}</span>
              </td>
              <td class="px-6 py-4">
                <span v-if="m.is_active" class="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100">启用</span>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100">停用</span>
              </td>
              <td class="px-6 py-4 flex items-center gap-2 flex-wrap">
                <button type="button" @click="editModel(m)" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">编辑</button>
                <button type="button" @click="deleteModel(m)" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-red-600 hover:bg-red-700">删除</button>
              </td>
            </tr>
            <tr v-if="!models.length && !loading">
              <td colspan="5" class="px-6 py-10 text-center text-amber-500 font-medium">暂无模型</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <h3 class="text-lg font-black text-amber-950 tracking-tight">本地音乐资源</h3>
        <div class="flex items-center gap-3 flex-wrap">
          <button type="button" @click="syncAssets" :disabled="loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">
            同步历史
          </button>
          <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-800">
            <input v-model="includeDeleted" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            显示已删除
          </label>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
        <input v-model="assetQuery" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="搜索标题或URL" />
        <input v-model="assetCategory" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="分类（可选）" />
        <select v-model="assetSourceType" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm">
          <option value="">全部来源</option>
          <option value="generation">generation</option>
          <option value="upload">upload</option>
        </select>
      </div>

      <div class="flex items-center gap-2 flex-wrap">
        <input v-model="batchCategory" class="appearance-none rounded-xl px-4 py-2 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm" placeholder="批量设置分类" />
        <button type="button" @click="applyBatchCategory" :disabled="!selectedAssetIds.length" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">
          批量分类
        </button>
        <button type="button" @click="batchDelete" :disabled="!selectedAssetIds.length" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-red-600 hover:bg-red-700 disabled:opacity-50">
          批量删除
        </button>
        <button type="button" @click="batchRestore" :disabled="!selectedAssetIds.length" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50">
          批量恢复
        </button>
        <button type="button" @click="clearSelection" :disabled="!selectedAssetIds.length" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">
          清空选择
        </button>
      </div>

      <div class="overflow-x-auto border border-amber-100 rounded-2xl">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black">
                <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
              </th>
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">标题</th>
              <th class="px-6 py-4 font-black">分类</th>
              <th class="px-6 py-4 font-black">来源</th>
              <th class="px-6 py-4 font-black">状态</th>
              <th class="px-6 py-4 font-black">音频</th>
              <th class="px-6 py-4 font-black">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in assets" :key="a.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4">
                <input type="checkbox" :checked="selectedSet.has(String(a.id))" @change="toggleSelect(a.id)" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
              </td>
              <td class="px-6 py-4 font-semibold text-amber-900">{{ a.id }}</td>
              <td class="px-6 py-4 text-amber-900 font-semibold">{{ a.title }}</td>
              <td class="px-6 py-4 text-amber-800">{{ a.category || '-' }}</td>
              <td class="px-6 py-4 text-amber-700">{{ a.source_type }}</td>
              <td class="px-6 py-4">
                <span v-if="a.is_deleted" class="px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100">已删除</span>
                <span v-else class="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100">正常</span>
              </td>
              <td class="px-6 py-4">
                <audio v-if="a.file_url" controls preload="none" :src="a.file_url" class="h-8 w-56"></audio>
              </td>
              <td class="px-6 py-4 flex items-center gap-2 flex-wrap">
                <button type="button" @click.stop.prevent="renameAsset(a)" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">重命名</button>
                <button type="button" @click.stop.prevent="setAssetCategory(a)" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">分类</button>
                <button type="button" v-if="!a.is_deleted" @click.stop.prevent="deleteAsset(a)" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-red-600 hover:bg-red-700">删除</button>
                <button type="button" v-else @click.stop.prevent="restoreAsset(a)" class="px-3 py-2 rounded-lg text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700">恢复</button>
              </td>
            </tr>
            <tr v-if="!assets.length && !loading">
              <td colspan="8" class="px-6 py-10 text-center text-amber-500 font-medium">暂无资源</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between px-6 py-4 bg-amber-50/40 rounded-2xl border border-amber-100">
        <div class="text-xs text-amber-700 font-medium">总数：{{ assetTotal }}</div>
        <div class="flex items-center gap-2">
          <button type="button" @click="prevAssetPage" :disabled="assetSkip <= 0 || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">上一页</button>
          <button type="button" @click="nextAssetPage" :disabled="assetSkip + assetLimit >= assetTotal || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">下一页</button>
        </div>
      </div>
    </section>

    <div v-if="confirmDialog.visible" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40" @click="handleConfirmCancel"></div>
      <div class="relative w-full max-w-md bg-white rounded-2xl border border-amber-100 shadow-2xl p-6 space-y-4">
        <h4 class="text-lg font-black text-amber-950">{{ confirmDialog.title }}</h4>
        <p class="text-sm text-amber-800 leading-relaxed">{{ confirmDialog.message }}</p>
        <div class="flex items-center justify-end gap-2 pt-2">
          <button type="button" @click="handleConfirmCancel" class="px-4 py-2 rounded-xl text-sm font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50">
            取消
          </button>
          <button type="button" @click="handleConfirmOk" :class="confirmDialog.danger ? 'px-4 py-2 rounded-xl text-sm font-bold text-white bg-red-600 hover:bg-red-700' : 'px-4 py-2 rounded-xl text-sm font-bold text-white bg-amber-500 hover:bg-amber-600'">
            确定
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api } from '../lib/api'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'

const router = useRouter()
const authStore = useAuthStore()

const activeTab = ref('users')

const users = ref([])
const total = ref(0)
const skip = ref(0)
const limit = ref(20)
const loading = ref(false)
const actionLoadingId = ref(null)
const error = ref('')

const announcements = ref([])
const announcementForm = reactive({
  id: null,
  title: '',
  content: '',
  level: 'info',
  pinned: false,
  is_active: true,
  start_at: '',
  end_at: ''
})

const events = ref([])
const unresolvedOnly = ref(true)

const eventSummary = computed(() => {
  const items = Array.isArray(events.value) ? events.value : []
  const total = items.length
  const unresolved = items.filter((e) => !e?.is_resolved).length
  const since = Date.now() - 24 * 3600 * 1000
  const last24h = items.filter((e) => {
    const t = new Date(e?.created_at || '').getTime()
    return !Number.isNaN(t) && t >= since
  }).length
  const timeouts = items.filter((e) => {
    const m = String(e?.message || '').toLowerCase()
    const d = String(e?.detail || '').toLowerCase()
    return m.includes('timeout') || d.includes('timeout') || m.includes('timed out') || d.includes('timed out')
  }).length

  const groupTop = (arr, keyFn, topN = 8) => {
    const map = new Map()
    for (const x of arr) {
      const k = keyFn(x)
      if (!k) continue
      map.set(k, (map.get(k) || 0) + 1)
    }
    return Array.from(map.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, topN)
  }

  const remoteFailures = groupTop(
    items.filter((e) => String(e?.source || '') === 'api.remote.generate'),
    (e) => {
      const d = String(e?.detail || '').trim()
      if (d) return d.slice(0, 120)
      const m = String(e?.message || '').trim()
      return m ? m.slice(0, 120) : ''
    },
    10
  )

  const topSources = groupTop(items, (e) => String(e?.source || '').trim(), 10)
  return { total, unresolved, last24h, timeouts, remoteFailures, topSources }
})

const models = ref([])
const modelTypeFilter = ref('')
const modelForm = reactive({
  id: null,
  model_name: '',
  model_type: 'generation',
  description: '',
  api_url: '',
  is_active: true,
  is_default: false
})

const assets = ref([])
const assetTotal = ref(0)
const assetSkip = ref(0)
const assetLimit = ref(20)
const includeDeleted = ref(true)
const assetQuery = ref('')
const assetCategory = ref('')
const assetSourceType = ref('')
const selectedSet = ref(new Set())
const batchCategory = ref('')
const confirmDialog = reactive({
  visible: false,
  title: '请确认操作',
  message: '',
  danger: true
})
let confirmResolver = null

const selectedAssetIds = computed(() => Array.from(selectedSet.value).map((v) => Number(v)).filter((v) => !Number.isNaN(v)))
const allSelected = computed(() => !!assets.value.length && assets.value.every((a) => selectedSet.value.has(String(a.id))))

const tabClass = (active) => {
  return active
    ? 'px-4 py-2 rounded-xl text-sm font-bold bg-amber-500 text-white shadow shadow-amber-200'
    : 'px-4 py-2 rounded-xl text-sm font-bold bg-white text-amber-800 border border-amber-200 hover:bg-amber-50'
}

const formatDate = (v) => {
  if (!v) return '-'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return d.toLocaleString()
}

const levelPill = (level) => {
  const l = String(level || '').toLowerCase()
  if (l === 'warning') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200'
  if (l === 'error') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100'
  if (l === 'success') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100'
  return 'px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100'
}

const askConfirm = ({ title = '请确认操作', message = '', danger = true } = {}) => {
  return new Promise((resolve) => {
    confirmDialog.title = title
    confirmDialog.message = message
    confirmDialog.danger = danger
    confirmDialog.visible = true
    confirmResolver = resolve
  })
}

const handleConfirmCancel = () => {
  confirmDialog.visible = false
  if (confirmResolver) {
    confirmResolver(false)
    confirmResolver = null
  }
}

const handleConfirmOk = () => {
  confirmDialog.visible = false
  if (confirmResolver) {
    confirmResolver(true)
    confirmResolver = null
  }
}

const fetchUsers = async () => {
  loading.value = true
  error.value = ''
  try {
    const response = await api.get('/api/v1/admin/users', {
      params: { skip: skip.value, limit: limit.value }
    })
    total.value = response.data.total ?? 0
    users.value = response.data.items ?? []
  } catch (err) {
    error.value = err.response?.data?.detail || '获取用户列表失败'
    if (err.response?.status === 403) {
      router.push('/')
    }
  } finally {
    loading.value = false
  }
}

const fetchAnnouncements = async () => {
  loading.value = true
  error.value = ''
  try {
    const response = await api.get('/api/v1/admin/announcements', { params: { skip: 0, limit: 50, include_inactive: true } })
    announcements.value = response.data.items ?? []
  } catch (err) {
    error.value = err.response?.data?.detail || '获取公告失败'
  } finally {
    loading.value = false
  }
}

const resetAnnouncementForm = () => {
  announcementForm.id = null
  announcementForm.title = ''
  announcementForm.content = ''
  announcementForm.level = 'info'
  announcementForm.pinned = false
  announcementForm.is_active = true
  announcementForm.start_at = ''
  announcementForm.end_at = ''
}

const editAnnouncement = (a) => {
  announcementForm.id = a.id
  announcementForm.title = a.title
  announcementForm.content = a.content
  announcementForm.level = a.level
  announcementForm.pinned = !!a.pinned
  announcementForm.is_active = !!a.is_active
  
  // Format datetime for datetime-local input
  const formatForInput = (dateStr) => {
    if (!dateStr) return ''
    const d = new Date(dateStr)
    // Adjust for local timezone offset to display correctly in input
    const tzOffset = d.getTimezoneOffset() * 60000
    const localISOTime = (new Date(d - tzOffset)).toISOString().slice(0, 16)
    return localISOTime
  }
  
  announcementForm.start_at = formatForInput(a.start_at)
  announcementForm.end_at = formatForInput(a.end_at)
  
  // 滚动到表单区域
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const saveAnnouncement = async () => {
  loading.value = true
  error.value = ''
  try {
    const payload = {
      title: announcementForm.title,
      content: announcementForm.content,
      level: announcementForm.level,
      pinned: announcementForm.pinned,
      is_active: announcementForm.is_active,
      start_at: announcementForm.start_at ? new Date(announcementForm.start_at).toISOString() : null,
      end_at: announcementForm.end_at ? new Date(announcementForm.end_at).toISOString() : null
    }
    if (announcementForm.id) {
      await api.put(`/api/v1/admin/announcements/${announcementForm.id}`, payload)
    } else {
      await api.post('/api/v1/admin/announcements', payload)
    }
    resetAnnouncementForm()
    await fetchAnnouncements()
  } catch (err) {
    error.value = err.response?.data?.detail || '保存公告失败'
  } finally {
    loading.value = false
  }
}

const deleteAnnouncement = async (a) => {
  const ok = await askConfirm({ title: '删除公告', message: `确认删除公告：${a.title}？`, danger: true })
  if (!ok) return // 用户点击了取消，强行终止后续代码
  
  loading.value = true
  error.value = ''
  try {
    await api.delete(`/api/v1/admin/announcements/${a.id}`)
    await fetchAnnouncements()
  } catch (err) {
    error.value = err.response?.data?.detail || '删除公告失败'
  } finally {
    loading.value = false
  }
}

const fetchEvents = async () => {
  loading.value = true
  error.value = ''
  try {
    const response = await api.get('/api/v1/admin/system/events', { params: { skip: 0, limit: 100, unresolved_only: unresolvedOnly.value } })
    events.value = response.data.items ?? []
  } catch (err) {
    error.value = err.response?.data?.detail || '获取事件失败'
  } finally {
    loading.value = false
  }
}

const fetchModels = async () => {
  loading.value = true
  error.value = ''
  try {
    const response = await api.get('/api/v1/admin/models', { 
      params: { 
        skip: 0, 
        limit: 100, 
        model_type: modelTypeFilter.value || undefined 
      } 
    })
    models.value = response.data.items ?? []
  } catch (err) {
    error.value = err.response?.data?.detail || '获取模型失败'
  } finally {
    loading.value = false
  }
}

const resetModelForm = () => {
  modelForm.id = null
  modelForm.model_name = ''
  modelForm.model_type = 'generation'
  modelForm.description = ''
  modelForm.api_url = ''
  modelForm.is_active = true
  modelForm.is_default = false
}

const editModel = (m) => {
  modelForm.id = m.id
  modelForm.model_name = m.model_name
  modelForm.model_type = m.model_type
  modelForm.description = m.description || ''
  modelForm.api_url = m.api_url || ''
  modelForm.is_active = !!m.is_active
  modelForm.is_default = !!m.is_default
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const saveModel = async () => {
  loading.value = true
  error.value = ''
  try {
    const payload = {
      model_name: modelForm.model_name,
      model_type: modelForm.model_type,
      description: modelForm.description || null,
      api_url: modelForm.api_url || null,
      is_active: modelForm.is_active,
      is_default: modelForm.is_default
    }
    if (modelForm.id) {
      await api.put(`/api/v1/admin/models/${modelForm.id}`, payload)
    } else {
      await api.post('/api/v1/admin/models', payload)
    }
    resetModelForm()
    await fetchModels()
  } catch (err) {
    error.value = err.response?.data?.detail || '保存模型失败'
  } finally {
    loading.value = false
  }
}

const deleteModel = async (m) => {
  const ok = await askConfirm({ title: '删除模型', message: `确认删除模型：${m.model_name}？`, danger: true })
  if (!ok) return
  loading.value = true
  error.value = ''
  try {
    await api.delete(`/api/v1/admin/models/${m.id}`)
    await fetchModels()
  } catch (err) {
    error.value = err.response?.data?.detail || '删除模型失败'
  } finally {
    loading.value = false
  }
}

const resolveEvent = async (e) => {
  actionLoadingId.value = e.id
  error.value = ''
  try {
    await api.put(`/api/v1/admin/system/events/${e.id}/resolve`)
    await fetchEvents()
  } catch (err) {
    error.value = err.response?.data?.detail || '操作失败'
  } finally {
    actionLoadingId.value = null
  }
}

const fetchAssets = async () => {
  loading.value = true
  error.value = ''
  try {
    const response = await api.get('/api/v1/admin/assets', {
      params: {
        skip: assetSkip.value,
        limit: assetLimit.value,
        q: assetQuery.value || undefined,
        category: assetCategory.value || undefined,
        source_type: assetSourceType.value || undefined,
        include_deleted: includeDeleted.value
      }
    })
    assetTotal.value = response.data.total ?? 0
    assets.value = response.data.items ?? []
  } catch (err) {
    error.value = err.response?.data?.detail || '获取资源失败'
  } finally {
    loading.value = false
  }
}

const syncAssets = async () => {
  const ok = await askConfirm({ title: '同步资源', message: '确认同步历史记录到资源库？', danger: false })
  if (!ok) return
  loading.value = true
  error.value = ''
  try {
    const res = await api.post('/api/v1/admin/assets/sync')
    await fetchAssets()
    window.alert(`同步完成：新增 ${res.data.created ?? 0} 条`)
  } catch (err) {
    error.value = err.response?.data?.detail || '同步失败'
  } finally {
    loading.value = false
  }
}

const toggleSelect = (id) => {
  const s = new Set(selectedSet.value)
  const key = String(id)
  if (s.has(key)) s.delete(key)
  else s.add(key)
  selectedSet.value = s
}

const toggleSelectAll = () => {
  if (allSelected.value) {
    selectedSet.value = new Set()
    return
  }
  selectedSet.value = new Set(assets.value.map((a) => String(a.id)))
}

const clearSelection = () => {
  selectedSet.value = new Set()
}

const applyBatchCategory = async () => {
  if (!selectedAssetIds.value.length) return
  loading.value = true
  error.value = ''
  try {
    await api.post('/api/v1/admin/assets/batch/update', { asset_ids: selectedAssetIds.value, category: batchCategory.value || null })
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '批量分类失败'
  } finally {
    loading.value = false
  }
}

const batchDelete = async () => {
  if (!selectedAssetIds.value.length) return
  const ok = await askConfirm({ title: '批量删除', message: '确认批量删除选中资源？', danger: true })
  if (!ok) return
  loading.value = true
  error.value = ''
  try {
    await api.post('/api/v1/admin/assets/batch/update', { asset_ids: selectedAssetIds.value, is_deleted: true })
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '批量删除失败'
  } finally {
    loading.value = false
  }
}

const batchRestore = async () => {
  if (!selectedAssetIds.value.length) return
  loading.value = true
  error.value = ''
  try {
    await api.post('/api/v1/admin/assets/batch/update', { asset_ids: selectedAssetIds.value, is_deleted: false })
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '批量恢复失败'
  } finally {
    loading.value = false
  }
}

const renameAsset = async (a) => {
  const v = window.prompt('请输入新标题', a.title || '')
  if (v === null) return
  actionLoadingId.value = a.id
  error.value = ''
  try {
    await api.put(`/api/v1/admin/assets/${a.id}`, { title: v })
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '重命名失败'
  } finally {
    actionLoadingId.value = null
  }
}

const setAssetCategory = async (a) => {
  const v = window.prompt('请输入分类（留空清除）', a.category || '')
  if (v === null) return
  actionLoadingId.value = a.id
  error.value = ''
  try {
    await api.put(`/api/v1/admin/assets/${a.id}`, { category: v || null })
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '设置分类失败'
  } finally {
    actionLoadingId.value = null
  }
}

const deleteAsset = async (a) => {
  const ok = await askConfirm({ title: '删除资源', message: `确认删除资源：${a.title}？`, danger: true })
  if (!ok) return
  actionLoadingId.value = a.id
  error.value = ''
  try {
    await api.delete(`/api/v1/admin/assets/${a.id}`)
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '删除失败'
  } finally {
    actionLoadingId.value = null
  }
}

const restoreAsset = async (a) => {
  actionLoadingId.value = a.id
  error.value = ''
  try {
    await api.put(`/api/v1/admin/assets/${a.id}/restore`)
    await fetchAssets()
  } catch (err) {
    error.value = err.response?.data?.detail || '恢复失败'
  } finally {
    actionLoadingId.value = null
  }
}

const deactivateUser = async (u) => {
  const ok = await askConfirm({ title: '封禁用户', message: `确认封禁用户：${u.email}？`, danger: true })
  if (!ok) return
  actionLoadingId.value = u.id
  error.value = ''
  try {
    await api.delete(`/api/v1/admin/users/${u.id}`)
    await fetchUsers()
  } catch (err) {
    error.value = err.response?.data?.detail || '操作失败'
  } finally {
    actionLoadingId.value = null
  }
}

const activateUser = async (u) => {
  const ok = await askConfirm({ title: '解封用户', message: `确认解封用户：${u.email}？`, danger: false })
  if (!ok) return
  actionLoadingId.value = u.id
  error.value = ''
  try {
    await api.put(`/api/v1/admin/users/${u.id}/activate`)
    await fetchUsers()
  } catch (err) {
    error.value = err.response?.data?.detail || '操作失败'
  } finally {
    actionLoadingId.value = null
  }
}

const prevPage = async () => {
  skip.value = Math.max(0, skip.value - limit.value)
  await fetchUsers()
}

const nextPage = async () => {
  skip.value = skip.value + limit.value
  await fetchUsers()
}

const prevAssetPage = async () => {
  assetSkip.value = Math.max(0, assetSkip.value - assetLimit.value)
  await fetchAssets()
}

const nextAssetPage = async () => {
  assetSkip.value = assetSkip.value + assetLimit.value
  await fetchAssets()
}

const refresh = async () => {
  if (activeTab.value === 'users') return fetchUsers()
  if (activeTab.value === 'announcements') return fetchAnnouncements()
  if (activeTab.value === 'events') return fetchEvents()
  if (activeTab.value === 'models') return fetchModels()
  return fetchAssets()
}

watch(unresolvedOnly, async () => {
  if (activeTab.value === 'events') {
    await fetchEvents()
  }
})

watch(modelTypeFilter, async () => {
  if (activeTab.value === 'models') {
    await fetchModels()
  }
})

watch([includeDeleted, assetSourceType], async () => {
  if (activeTab.value === 'assets') {
    assetSkip.value = 0
    await fetchAssets()
  }
})

watch([assetQuery, assetCategory], async () => {
  if (activeTab.value === 'assets') {
    assetSkip.value = 0
    await fetchAssets()
  }
})

watch(activeTab, async () => {
  error.value = ''
  if (activeTab.value === 'users') await fetchUsers()
  else if (activeTab.value === 'announcements') await fetchAnnouncements()
  else if (activeTab.value === 'events') await fetchEvents()
  else if (activeTab.value === 'models') await fetchModels()
  else await fetchAssets()
})

onMounted(async () => {
  if (!authStore.user && authStore.isAuthenticated) {
    try {
      await authStore.fetchMe()
    } catch (e) {
      await authStore.logout()
      router.push('/login')
      return
    }
  }
  await fetchUsers()
})
</script>
