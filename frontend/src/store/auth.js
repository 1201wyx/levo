import { defineStore } from 'pinia'
import { api } from '../lib/api'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null,
    token: localStorage.getItem('token') || null,
  }),
  getters: {
    isAuthenticated: (state) => !!state.token,
    isAdmin: (state) => !!state.user?.is_admin,
  },
  actions: {
    async fetchMe() {
      const response = await api.get('/api/v1/users/me')
      this.user = response.data
      return this.user
    },
    async login(identifier, password) {
      const response = await api.post('/api/v1/auth/login', { identifier, password })
      this.token = response.data.access_token
      localStorage.setItem('token', this.token)
      await this.fetchMe()
    },
    async logout() {
      this.user = null
      this.token = null
      localStorage.removeItem('token')
    }
  }
})
