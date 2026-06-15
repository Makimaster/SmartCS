import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'chat', component: () => import('@/views/Chat.vue') },
    { path: '/login', name: 'login', component: () => import('@/views/Login.vue') },
    {
      path: '/admin',
      component: () => import('@/views/admin/AdminLayout.vue'),
      children: [
        {
          path: 'knowledge',
          name: 'knowledge',
          component: () => import('@/views/admin/KnowledgeManagement.vue'),
        },
        {
          path: 'tickets',
          name: 'tickets',
          component: () => import('@/views/admin/TicketManagement.vue'),
        },
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/views/admin/Dashboard.vue'),
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/admin/Settings.vue'),
        },
      ],
    },
  ],
})

export default router
