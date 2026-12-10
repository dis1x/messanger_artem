import AdminPanelView from '@/Views/AdminPanelView.vue'
import AuthView from '@/Views/AuthView.vue'
import HomeView from '@/Views/HomeView.vue'
import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      name: "chats",
      component: HomeView,
      path: "/chats"
    },
    {
      name: "Auth",
      component: AuthView,
      path: "/"
    },
    {
      name: "AdminPanel",
      component: AdminPanelView,
      path: "/admin-panel"
    }
  ],
})

router.beforeEach(async (to) => {
  if (to.path === '/chats' && sessionStorage.getItem('messenger-user-mode') === 'guest') return true
  if (to.path === '/chats' && !sessionStorage.getItem('art-token')) return '/'
  if (to.path !== '/admin-panel') return true
  const token = sessionStorage.getItem('art-token')
  if (!token) return '/'
  try {
    const response = await fetch('/api/me', { headers: { Authorization: `Bearer ${token}` } })
    const payload = await response.json() as { user?: { email?: string; role?: string } }
    if (response.ok && payload.user?.email?.toLowerCase() === 'tarachyovaa@mer.ci.nsu.ru' && payload.user.role === 'admin') return true
  } catch { /* API недоступен, доступ закрывается */ }
  return '/chats'
})

export default router
