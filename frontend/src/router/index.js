import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import TaskView from '../views/TaskView.vue'
import WorksView from '../views/WorksView.vue'
import WorkDetailView from '../views/WorkDetailView.vue'
import { session } from '../api'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/tasks/:id', name: 'task', component: TaskView },
    { path: '/works', name: 'works', component: WorksView },
    { path: '/works/:id', name: 'work-detail', component: WorkDetailView },
  ],
})

router.beforeEach((to) => {
  if (to.path !== '/' && !session.loggedIn) return '/'
})
export default router
