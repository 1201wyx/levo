<template>
  <div class="max-w-3xl mx-auto space-y-8 pb-24 text-amber-900">
    <header class="bg-white rounded-3xl border border-amber-100 shadow-xl p-8 flex items-center gap-6">
      <div class="w-20 h-20 rounded-2xl bg-amber-100 border border-amber-200 overflow-hidden flex items-center justify-center">
        <img v-if="me?.avatar_url" :src="me.avatar_url" class="w-full h-full object-cover" />
        <span v-else class="text-3xl font-black text-amber-700">{{ me?.username?.[0]?.toUpperCase() || 'U' }}</span>
      </div>
      <div class="flex-1">
        <div class="flex items-center gap-3 flex-wrap">
          <h2 class="text-2xl font-black text-amber-950 tracking-tight">{{ me?.username || '个人资料' }}</h2>
          <span v-if="me?.is_admin" class="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">管理员</span>
          <span v-if="me && !me.is_active" class="px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100">已注销</span>
        </div>
        <p class="mt-1 text-sm text-amber-600 font-medium">{{ me?.email }}</p>
      </div>
    </header>

    <section class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <h3 class="text-lg font-black text-amber-950 tracking-tight">编辑资料</h3>

      <div v-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-xl text-sm font-medium">
        {{ error }}
      </div>
      <div v-if="success" class="bg-emerald-50 border border-emerald-100 text-emerald-700 px-4 py-3 rounded-xl text-sm font-medium">
        {{ success }}
      </div>

      <form class="space-y-5" @submit.prevent="handleSave">
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">用户名</label>
          <input :value="me?.username || ''" disabled class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-700 bg-amber-50/50 sm:text-sm" />
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">邮箱</label>
          <input :value="me?.email || ''" disabled class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-700 bg-amber-50/50 sm:text-sm" />
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">个人简介</label>
          <textarea v-model="form.bio" rows="4" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="简单介绍一下你自己"></textarea>
        </div>
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-2">头像</label>
          <div class="flex flex-col gap-3 rounded-2xl border border-amber-200 bg-amber-50/40 p-4">
            <div class="flex items-center gap-4">
              <div class="w-16 h-16 rounded-2xl bg-white border border-amber-200 overflow-hidden flex items-center justify-center">
                <img v-if="avatarPreview" :src="avatarPreview" class="w-full h-full object-cover" />
                <img v-else-if="me?.avatar_url" :src="me.avatar_url" class="w-full h-full object-cover" />
                <span v-else class="text-2xl font-black text-amber-700">{{ me?.username?.[0]?.toUpperCase() || 'U' }}</span>
              </div>
              <div class="flex-1">
                <input type="file" accept="image/*" @change="onAvatarFileChange" class="block w-full text-sm text-amber-900" />
                <div v-if="avatarUploadError" class="mt-2 text-xs font-bold text-red-700">{{ avatarUploadError }}</div>
              </div>
            </div>
            <div class="flex gap-3">
              <button type="button" @click="uploadAvatar" :disabled="avatarUploading || !avatarFile" class="px-4 py-2 rounded-xl bg-amber-600 text-white text-xs font-black disabled:opacity-50">
                {{ avatarUploading ? '上传中...' : '上传头像' }}
              </button>
              <button type="button" @click="clearAvatarSelection" :disabled="avatarUploading" class="px-4 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black disabled:opacity-50">
                取消选择
              </button>
            </div>
            <div class="text-xs text-amber-700">支持 JPG/PNG/WEBP，最大 5MB。上传后会自动更新头像。</div>
          </div>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">年龄</label>
            <input v-model.number="form.age" type="number" min="0" max="150" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="例如：20" />
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">生日</label>
            <input v-model="form.birthday" type="date" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
          </div>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">星座</label>
            <input v-model="form.zodiac" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="例如：天蝎座" />
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">手机号</label>
            <input v-model="form.phone" type="tel" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="例如：13800000000" />
          </div>
        </div>

        <button type="submit" :disabled="saving" class="w-full flex justify-center py-3.5 px-4 border border-transparent text-sm font-bold rounded-xl text-white bg-amber-500 hover:bg-amber-600 shadow-lg shadow-amber-200 transition-all disabled:opacity-50">
          <span v-if="saving">正在保存...</span>
          <span v-else>保存修改</span>
        </button>
      </form>
    </section>

    <section class="bg-white rounded-3xl border border-amber-100 shadow-lg p-8 space-y-6">
      <h3 class="text-lg font-black text-amber-950 tracking-tight">修改密码</h3>
      <form class="space-y-4" @submit.prevent="handleChangePassword">
        <div>
          <label class="block text-sm font-semibold text-amber-800 mb-1">原密码</label>
          <input v-model="pwd.old_password" type="password" autocomplete="current-password" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">新密码</label>
            <input v-model="pwd.new_password" type="password" autocomplete="new-password" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="6-15位字母或数字" />
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">确认新密码</label>
            <input v-model="pwd.confirm_password" type="password" autocomplete="new-password" class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" />
          </div>
        </div>
        <button type="submit" :disabled="pwdLoading" class="w-full flex justify-center py-3.5 px-4 border border-transparent text-sm font-bold rounded-xl text-white bg-amber-500 hover:bg-amber-600 shadow-lg shadow-amber-200 transition-all disabled:opacity-50">
          <span v-if="pwdLoading">正在修改...</span>
          <span v-else>确认修改密码</span>
        </button>
      </form>
    </section>

    <section class="bg-white rounded-3xl border border-red-100 shadow-lg p-8 space-y-4">
      <h3 class="text-lg font-black text-red-700 tracking-tight">账号注销</h3>
      <p class="text-sm text-amber-700 leading-relaxed">
        注销后账号会被逻辑删除，无法再登录。你仍可以联系管理员恢复账号。
      </p>
      <button @click="handleDeactivate" :disabled="deactivating" class="w-full flex justify-center py-3.5 px-4 border border-transparent text-sm font-bold rounded-xl text-white bg-red-600 hover:bg-red-700 shadow-lg shadow-red-200 transition-all disabled:opacity-50">
        <span v-if="deactivating">正在注销...</span>
        <span v-else>注销账号</span>
      </button>
    </section>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '../lib/api'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'

const router = useRouter()
const authStore = useAuthStore()

const me = ref(null)
const saving = ref(false)
const deactivating = ref(false)
const pwdLoading = ref(false)
const error = ref('')
const success = ref('')
const avatarFile = ref(null)
const avatarPreview = ref('')
const avatarUploading = ref(false)
const avatarUploadError = ref('')

const form = reactive({
  bio: '',
  avatar_url: '',
  age: null,
  birthday: '',
  zodiac: '',
  phone: ''
})

const pwd = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const fetchMe = async () => {
  const response = await api.get('/api/v1/users/me')
  me.value = response.data
  form.bio = me.value?.bio || ''
  form.avatar_url = me.value?.avatar_url || ''
  form.age = me.value?.age ?? null
  form.birthday = me.value?.birthday ? String(me.value.birthday).slice(0, 10) : ''
  form.zodiac = me.value?.zodiac || ''
  form.phone = me.value?.phone || ''
  localStorage.setItem('is_admin', me.value?.is_admin ? '1' : '0')
}

const clearAvatarSelection = () => {
  avatarFile.value = null
  avatarUploadError.value = ''
  if (avatarPreview.value) URL.revokeObjectURL(avatarPreview.value)
  avatarPreview.value = ''
}

const onAvatarFileChange = (e) => {
  const file = e.target?.files?.[0]
  clearAvatarSelection()
  if (!file) return
  avatarFile.value = file
  avatarPreview.value = URL.createObjectURL(file)
}

const uploadAvatar = async () => {
  avatarUploadError.value = ''
  if (!avatarFile.value) return
  avatarUploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', avatarFile.value)
    const res = await api.post('/api/v1/users/me/avatar', fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    me.value = res.data
    form.avatar_url = me.value?.avatar_url || ''
    success.value = '头像上传成功'
    clearAvatarSelection()
  } catch (err) {
    avatarUploadError.value = err.response?.data?.detail || '头像上传失败'
  } finally {
    avatarUploading.value = false
  }
}

const handleSave = async () => {
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const payload = {
      bio: form.bio,
      avatar_url: form.avatar_url,
      age: form.age,
      birthday: form.birthday || null,
      zodiac: form.zodiac,
      phone: form.phone
    }
    const response = await api.put('/api/v1/users/me', payload)
    me.value = response.data
    success.value = '保存成功'
  } catch (err) {
    error.value = err.response?.data?.detail || '保存失败'
  } finally {
    saving.value = false
  }
}

const handleChangePassword = async () => {
  error.value = ''
  success.value = ''
  if (!pwd.old_password) {
    error.value = '请输入原密码'
    return
  }
  if (pwd.new_password.length < 6 || pwd.new_password.length > 15) {
    error.value = '新密码长度需在6-15位之间'
    return
  }
  if (!/^[A-Za-z0-9]+$/.test(pwd.new_password)) {
    error.value = '新密码只能由字母和数字组成'
    return
  }
  if (pwd.new_password !== pwd.confirm_password) {
    error.value = '两次输入的新密码不一致'
    return
  }
  pwdLoading.value = true
  try {
    await api.put('/api/v1/users/me/password', {
      old_password: pwd.old_password,
      new_password: pwd.new_password
    })
    pwd.old_password = ''
    pwd.new_password = ''
    pwd.confirm_password = ''
    success.value = '密码修改成功'
  } catch (err) {
    error.value = err.response?.data?.detail || '密码修改失败'
  } finally {
    pwdLoading.value = false
  }
}

const handleDeactivate = async () => {
  error.value = ''
  success.value = ''
  const ok = window.confirm('确认注销账号？注销后将无法登录。')
  if (!ok) return
  deactivating.value = true
  try {
    await api.delete('/api/v1/users/me')
    await authStore.logout()
    router.push('/login')
  } catch (err) {
    error.value = err.response?.data?.detail || '注销失败'
  } finally {
    deactivating.value = false
  }
}

onMounted(async () => {
  try {
    await fetchMe()
  } catch (err) {
    await authStore.logout()
    router.push('/login')
  }
})
</script>
