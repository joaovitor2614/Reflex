import '@fontsource-variable/archivo/wdth.css'
import './assets/styles/tokens.css'
import './assets/styles/base.css'
import './assets/styles/vuetify.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import { createReflexVuetify } from './plugins/vuetify'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(createReflexVuetify())

app.mount('#app')
