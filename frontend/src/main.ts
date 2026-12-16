import { createApp } from 'vue'
import App from './App.vue'
import { pruneOtherBuilds } from './readCache'
import './style.css'
import './shell.css'
import './practice.css'
import './study.css'
import './library.css'
import './settings.css'
import './card.css'
import './theme.css'

pruneOtherBuilds()
createApp(App).mount('#app')
