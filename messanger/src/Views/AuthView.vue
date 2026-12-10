<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const isRegistered = ref(false)
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const authError = ref('')
const isLoading = ref(false)
const router = useRouter()

function continueAsGuest() {
  sessionStorage.setItem('messenger-user-mode', 'guest')
}

function continueAsUser() {
  sessionStorage.setItem('messenger-user-mode', 'user')
}

async function submitAuth() {
  authError.value = ''
  if (isRegistered.value && password.value !== confirmPassword.value) { authError.value = 'Пароли не совпадают'; return }
  if (!email.value.trim() || !password.value) { authError.value = 'Введите почту и пароль'; return }
  isLoading.value = true
  try {
    const endpoint = isRegistered.value ? '/api/auth/register' : '/api/auth/login'
    const response = await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: email.value.trim(), password: password.value }) })
    const payload = await response.json().catch(() => ({})) as { token?: string; error?: string; user?: { email: string; role: string } }
    if (!response.ok || !payload.token) { authError.value = payload.error || `Сервер отклонил запрос (${response.status})`; return }
    sessionStorage.setItem('art-token', payload.token)
    if (payload.user) sessionStorage.setItem('art-user', JSON.stringify(payload.user))
    continueAsUser()
    await router.push('/chats')
  } catch {
    authError.value = 'Сервер ART недоступен. Проверьте, запущен ли backend на порту 3000.'
  } finally {
    isLoading.value = false
  }
}

async function continueAsGuestAndOpen() {
  continueAsGuest()
  await router.push('/chats')
}
</script>

<template>
  <div class="auth">
    <div class="auth-brand"><span>А</span> ART</div>
    <div class="auth-card">
      <h1>{{ isRegistered ? 'Создать аккаунт' : 'С возвращением' }}</h1>
      <p class="auth-subtitle">{{ isRegistered ? 'Заполните данные, чтобы начать общаться' : 'Войдите, чтобы продолжить общение' }}</p>
      <section><p>Электронная почта</p><input v-model="email" type="text" placeholder="name@mer.ci.nsu.ru"/></section>
      <section><p>Пароль</p><input v-model="password" type="password" placeholder="Введите пароль"/></section>
      <section v-if="isRegistered"><p>Подтвердите пароль</p><input v-model="confirmPassword" type="password" placeholder="Повторите пароль"/></section>
      <p v-if="authError" class="auth-error">{{ authError }}</p>
      <button class="auth-submit" v-if="!isRegistered" :disabled="isLoading" @click="submitAuth">{{ isLoading ? 'Проверка...' : 'Войти' }} <span>→</span></button>
      <button class="auth-submit" v-if="isRegistered" :disabled="isLoading" @click="submitAuth">{{ isLoading ? 'Создание...' : 'Зарегистрироваться' }} <span>→</span></button>
      <button class="guest-button" @click="continueAsGuestAndOpen">Продолжить как гость</button>
      <div class="auth-switch"><a @click="isRegistered = true" v-if="!isRegistered">Впервые здесь? Создать аккаунт</a><a @click="isRegistered = false" v-if="isRegistered">Уже есть аккаунт? Войти</a></div>
    </div>
  </div>
</template>

<style scoped>
.auth{min-height:100vh;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:28px;padding:35px 20px;color:#f5f7ff;background:radial-gradient(circle at 15% 85%,#283ac044,transparent 35%),linear-gradient(125deg,#080e34,#111a55);font-family:Inter,system-ui,sans-serif}.auth-brand{font-size:22px;font-weight:700;letter-spacing:-.8px}.auth-brand>span{display:inline-grid;place-items:center;width:36px;height:36px;margin-right:9px;border-radius:11px;background:linear-gradient(145deg,#667bff,#1726ad);font-size:25px}.auth-brand span:last-child{color:#94a2ff}.auth-card{width:min(390px,100%);padding:32px;border:1px solid #ffffff1c;border-radius:22px;background:#ffffff0d;box-shadow:0 24px 80px #03082a66;backdrop-filter:blur(18px)}.auth-card h1{margin:0;font-size:25px;letter-spacing:-.7px}.auth-subtitle{margin:8px 0 27px;color:#a8b2d1;font-size:12px}.auth section{display:flex;flex-direction:column;gap:8px;margin-bottom:16px}.auth section p{margin:0;color:#e4e8fc;font-size:11px}.auth input{height:45px;width:100%;padding:0 13px;border:1px solid #ffffff20;border-radius:10px;outline:none;background:#090f32aa;color:#fff;font:12px Inter}.auth input:focus{border-color:#7283ff;box-shadow:0 0 0 3px #4259e522}.auth input::placeholder{color:#707da9}.auth-error{margin:-8px 0 12px;color:#ff8f9f;font-size:11px}.auth-submit,.guest-button{width:100%;height:46px;border-radius:10px;cursor:pointer;font:12px Inter}.auth-submit{border:0;background:linear-gradient(105deg,#3048e0,#1726ad);color:#fff;font-weight:650}.auth-submit span{margin-left:8px;font-size:16px}.guest-button{margin-top:12px;border:1px solid #ffffff22;background:#ffffff08;color:#e8ebfa}.auth-switch{text-align:center;margin-top:22px;font-size:11px}.auth-switch a{color:#aab6ff;cursor:pointer}@media(max-width:430px){.auth-card{padding:25px 21px}}
</style>
