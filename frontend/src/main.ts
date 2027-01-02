import { createApp } from 'vue'
import App from './App.vue'
import { pruneReads } from './readCache'
import './style.css'
import './shell.css'
import './practice.css'
import './study.css'
import './library.css'
import './settings.css'
import './card.css'
import './theme.css'

pruneReads()
createApp(App).mount('#app')
