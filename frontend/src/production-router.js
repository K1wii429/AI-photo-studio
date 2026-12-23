import {createRouter,createWebHistory} from 'vue-router'
import Home from './pages/HomePage.vue'
const load=(folder,name)=>()=>import(`./pages/${folder}/${name}.vue`)
const router=createRouter({history:createWebHistory(),routes:[
 {path:'/',component:Home},
 {path:'/styles',component:load('user','StylesPage')},{path:'/login',component:load('user','LoginPage')},
 {path:'/studio',beforeEnter:to=>to.query.category==='idphoto'?'/id-photo':true,component:load('creation','StudioPage')},{path:'/id-photo',component:load('creation','IdPhotoPage')},{path:'/tools',alias:'/photo-tools',component:load('creation','LocalToolsPage')},{path:'/tasks',component:load('creation','TaskListPage')},{path:'/tasks/:id',component:load('creation','TaskPage')},
 {path:'/editor/:id',component:load('creation','EditorPage')},{path:'/works/:id',component:load('creation','EditorPage')},{path:'/works',component:load('user','WorksPage')},
 {path:'/orders',component:load('user','OrdersPage')},{path:'/orders/:id',component:load('user','OrderDetailPage')},{path:'/profile',component:load('user','ProfilePage')},
 {path:'/help',component:()=>import('./pages/HelpPage.vue')},{path:'/admin/:section?',component:load('management','AdminPage')},{path:'/staff',component:load('management','StaffPage')},
 {path:'/:pathMatch(.*)*',component:()=>import('./pages/NotFound.vue')}
]})
export default router
