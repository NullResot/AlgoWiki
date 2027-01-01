import { createApp } from "vue";
import { createPinia } from "pinia";

import App from "./App.vue";
import router from "./router";
import { initAuthStorageSync } from "./stores/auth";
import "./assets/theme.css";
import "./assets/motion.css";

const app = createApp(App);
app.use(createPinia());
app.use(router);
initAuthStorageSync(router);
app.mount("#app");
