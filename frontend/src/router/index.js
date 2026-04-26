import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import EditorView from '../views/EditorView.vue'

const routes = [
  {
    path: '/',
    name: 'home',
    component: HomeView
  },
  {
    path: '/editor/:fileId?',
    name: 'editor',
    component: EditorView,
    props: true
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
