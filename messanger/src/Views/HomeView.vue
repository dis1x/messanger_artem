<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'

type Chat = {
  id: number; name: string; preview: string; time: string; initials: string; kind: 'chat' | 'group' | 'channel';
  created_by?: number; member_role?: string; avatar_path?: string | null; description?: string | null; schedule?: string | null; unread_count?: number; last_message?: string | null; last_message_at?: string | null
}
type User = { id: number; name: string; email: string; role: string }
type Attachment = { path: string; name: string; size: number; type: string }
type Message = { id?: number; chat_id?: number; author_id: number; author_name?: string; text: string; created_at: string; pinned?: number; edited?: number; deleted?: number; own?: boolean; attachments?: Attachment[] }

const isMenuOpen = ref(false)
const clount_cl = ref(0)
const creationType = ref<'' | 'chat' | 'group' | 'channel'>('')
const search = ref('')
const messageSearch = ref('')
const isMessageSearchOpen = ref(false)
const selectedChatId = ref<number | null>(null)
const chats = ref<Chat[]>([])
const messageText = ref('')
const editingMessageId = ref<number | null>(null)
const messages = ref<Message[]>([])
const pinnedMessages = ref<Message[]>([])
const messagesContainer = ref<HTMLElement | null>(null)
const messageError = ref('')
const attachmentInput = ref<HTMLInputElement | null>(null)
const pendingAttachment = ref<Attachment | null>(null)
const attachmentError = ref('')
const attachmentUploading = ref(false)
const selectedMessageId = ref<number | null>(null)
const avatarInput = ref<HTMLInputElement | null>(null)
const chatMenuOpen = ref(false)
const chatName = ref('')
const chatDescription = ref('')
const chatSchedule = ref('')
const chatAvatarInput = ref<HTMLInputElement | null>(null)
const chatEditError = ref('')
const profileNotice = ref('')
const showEmojiPicker = ref(false)
let socket: WebSocket | null = null
const userName = ref(sessionStorage.getItem('messenger-user-mode') === 'guest' ? 'Гость' : 'Пользователь')
const userEmail = ref('')
const userNickname = ref(userName.value)
const currentUserId = ref(0)
const userAvatarPath = ref('')
const users = ref<User[]>([])
const selectedUserIds = ref<number[]>([])
const creationName = ref('')
const creationError = ref('')
const usersLoading = ref(false)
const userSearch = ref('')
try {
  const storedUser = JSON.parse(sessionStorage.getItem('art-user') || 'null') as { email?: string; name?: string; avatarPath?: string | null } | null
  userEmail.value = storedUser?.email || ''
  userNickname.value = storedUser?.name || userName.value
  userAvatarPath.value = storedUser?.avatarPath || ''
  if (storedUser?.name) userName.value = storedUser.name
} catch { userEmail.value = '' }
const isAdmin = computed(() => {
  try {
    const user = JSON.parse(sessionStorage.getItem('art-user') || 'null') as { email?: string; role?: string } | null
    return user?.role === 'admin'
  } catch { return false }
})

const visibleChats = computed(() => chats.value.filter((chat) => chat.name.toLowerCase().includes(search.value.toLowerCase()) || chat.preview.toLowerCase().includes(search.value.toLowerCase())))
const visibleMessages = computed(() => messages.value.filter((message) => !messageSearch.value || message.text.toLowerCase().includes(messageSearch.value.toLowerCase())))
const visibleUsers = computed(() => users.value.filter((user) => `${user.name} ${user.email}`.toLowerCase().includes(userSearch.value.toLowerCase())))
const selectedChat = computed(() => chats.value.find((chat) => chat.id === selectedChatId.value) ?? null)
const isChatAdmin = computed(() => {
  const chat = selectedChat.value
  if (!chat) return false
  return chat.member_role === 'owner' || chat.member_role === 'admin' || chat.created_by === currentUserId.value
})
const canWriteSelectedChat = computed(() => {
  const chat = selectedChat.value
  if (!chat) return false
  return chat.kind !== 'channel' || isChatAdmin.value
})
const canManageSelectedChat = computed(() => {
  const chat = selectedChat.value
  if (!chat) return false
  return chat.kind === 'chat' || isChatAdmin.value
})

function scrollMessagesToBottom() {
  void nextTick(() => requestAnimationFrame(() => {
    const container = messagesContainer.value
    if (container) container.scrollTop = container.scrollHeight
  }))
}

function messageDay(value: string) {
  const normalized = value.includes('T') ? value : value.replace(' ', 'T') + 'Z'
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? value.slice(0, 10) : date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })
}

function messageTime(value: string) {
  const normalized = value.includes('T') ? value : value.replace(' ', 'T') + 'Z'
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
}

function currentUserIdFromToken(token: string) {
  try {
    const part = token.split('.')[1]
    if (!part) return currentUserId.value
    return Number((JSON.parse(atob(part)) as { sub?: number }).sub || 0)
  } catch { return currentUserId.value }
}

onMounted(async () => {
  document.addEventListener('pointerdown', handleOutsideClick)
  window.addEventListener('focus', refreshOnFocus)
  const token = sessionStorage.getItem('art-token')
  if (!token) return
  const meResponse = await fetch('/api/me', { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (meResponse?.ok) {
    const me = await meResponse.json() as { user?: { name?: string; email?: string; role?: string; avatarPath?: string | null } }
    if (me.user) {
      userName.value = me.user.name || userName.value
      userNickname.value = me.user.name || userNickname.value
      userEmail.value = me.user.email || userEmail.value
      currentUserId.value = Number((me.user as { id?: number }).id || 0)
      userAvatarPath.value = me.user.avatarPath || ''
      sessionStorage.setItem('art-user', JSON.stringify(me.user))
    }
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  socket = new WebSocket(`${protocol}//${window.location.host}/ws?token=${encodeURIComponent(token)}`)
  socket.onmessage = (event) => {
    const payload = JSON.parse(event.data) as { type?: string; messageId?: number; chatId?: number; authorId?: number; authorName?: string; text?: string; createdAt?: string; attachment?: Attachment | null; chat?: { id: number; name: string | null; type: string; created_by?: number; member_role?: string; avatar_path?: string | null; description?: string | null; schedule?: string | null } }
    if (payload.type === 'error') { messageError.value = (payload as { error?: string }).error || 'Сообщение не отправлено'; return }
    if (payload.type === 'chat-updated' || payload.type === 'chat-created') {
      const incoming = payload.chat
      if (!incoming) return
      const existing = chats.value.find((item) => item.id === incoming.id)
      if (existing) {
        existing.name = incoming.name || existing.name
        existing.description = incoming.description
        existing.schedule = incoming.schedule
        existing.avatar_path = incoming.avatar_path
        existing.member_role = incoming.member_role || existing.member_role
        existing.initials = existing.name.slice(0, 2).toUpperCase()
      } else {
        chats.value.unshift({ id: incoming.id, name: incoming.name || 'Личный чат', preview: '', time: '', initials: (incoming.name || 'Ч').slice(0, 2).toUpperCase(), kind: incoming.type === 'private' ? 'chat' : incoming.type as Chat['kind'], created_by: incoming.created_by, member_role: incoming.member_role, avatar_path: incoming.avatar_path, description: incoming.description, schedule: incoming.schedule, unread_count: 0 })
      }
      return
    }
    if (payload.type !== 'message' || !payload.chatId || (!payload.text && !payload.attachment) || !payload.authorId) return
    const chat = chats.value.find((item) => item.id === payload.chatId)
    const own = payload.authorId === currentUserId.value
    if (chat) {
      chat.preview = payload.text || (payload.attachment ? `📎 ${payload.attachment.name}` : '')
      chat.last_message = chat.preview
      chat.last_message_at = payload.createdAt || new Date().toISOString()
      chat.time = messageTime(chat.last_message_at)
      chats.value = [chat, ...chats.value.filter((item) => item.id !== chat.id)]
      if (!own && payload.chatId !== selectedChatId.value) chat.unread_count = (chat.unread_count || 0) + 1
    }
    if (payload.chatId === selectedChatId.value) {
      messages.value.push({ id: payload.messageId, chat_id: payload.chatId, author_id: payload.authorId, author_name: payload.authorName, text: payload.text || '', created_at: payload.createdAt || new Date().toISOString(), own, attachments: payload.attachment ? [payload.attachment] : [] })
      scrollMessagesToBottom()
      void fetch(`/api/chats/${payload.chatId}/read`, { method: 'POST', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
    }
  }
  const response = await fetch('/api/chats', { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) return
  const payload = await response.json() as { chats: Array<{ id: number; name: string | null; type: string; created_by?: number; member_role?: string; avatar_path?: string | null; description?: string | null; schedule?: string | null; unread_count?: number; last_message?: string | null; last_message_at?: string | null }> }
  chats.value = payload.chats.map((chat) => ({ id: chat.id, name: chat.name || 'Личный чат', preview: chat.last_message || '', time: chat.last_message_at ? messageTime(chat.last_message_at) : '', initials: (chat.name || 'Ч').slice(0, 2).toUpperCase(), kind: chat.type === 'private' ? 'chat' : chat.type as Chat['kind'], created_by: chat.created_by, member_role: chat.member_role, avatar_path: chat.avatar_path, description: chat.description, schedule: chat.schedule, unread_count: chat.unread_count || 0, last_message: chat.last_message, last_message_at: chat.last_message_at }))
})

onUnmounted(() => {
  socket?.close()
  document.removeEventListener('pointerdown', handleOutsideClick)
  window.removeEventListener('focus', refreshOnFocus)
})

async function refreshChats(token = sessionStorage.getItem('art-token') || '') {
  if (!token) return
  const response = await fetch('/api/chats', { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) return
  const payload = await response.json() as { chats: Array<{ id: number; name: string | null; type: string; created_by?: number; member_role?: string; avatar_path?: string | null; description?: string | null; schedule?: string | null; unread_count?: number; last_message?: string | null; last_message_at?: string | null }> }
  const selectedId = selectedChatId.value
  chats.value = payload.chats.map((chat) => ({ id: chat.id, name: chat.name || 'Личный чат', preview: chat.last_message || '', time: chat.last_message_at ? messageTime(chat.last_message_at) : '', initials: (chat.name || 'Ч').slice(0, 2).toUpperCase(), kind: chat.type === 'private' ? 'chat' : chat.type as Chat['kind'], created_by: chat.created_by, member_role: chat.member_role, avatar_path: chat.avatar_path, description: chat.description, schedule: chat.schedule, unread_count: chat.id === selectedId ? 0 : chat.unread_count || 0, last_message: chat.last_message, last_message_at: chat.last_message_at }))
}

function refreshOnFocus() {
  void refreshChats()
}

function handleOutsideClick(event: PointerEvent) {
  const target = event.target
  if (!(target instanceof Element)) return
  if (!target.closest('.conversation-tools')) chatMenuOpen.value = false
  if (!target.closest('.message-wrap')) selectedMessageId.value = null
}

function sendMessage() {
  messageError.value = ''
  attachmentError.value = ''
  if (!selectedChat.value) return
  if (!socket || socket.readyState !== WebSocket.OPEN) { messageError.value = 'Соединение с сервером не установлено'; return }
  if (!messageText.value.trim() && !pendingAttachment.value) return
  if (editingMessageId.value) {
    void editMessage()
    return
  }
  socket.send(JSON.stringify({ chatId: selectedChat.value.id, text: messageText.value.trim(), attachment: pendingAttachment.value }))
  messageText.value = ''
  pendingAttachment.value = null
  if (attachmentInput.value) attachmentInput.value.value = ''
  scrollMessagesToBottom()
}

function openAttachmentPicker() {
  attachmentError.value = ''
  attachmentInput.value?.click()
}

async function uploadAttachment(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  const token = sessionStorage.getItem('art-token')
  if (!file || !token) return
  attachmentError.value = ''
  attachmentUploading.value = true
  const formData = new FormData()
  formData.append('file', file)
  const response = await fetch('/api/uploads', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: formData }).catch(() => null)
  attachmentUploading.value = false
  if (!response?.ok) {
    attachmentError.value = 'Не удалось загрузить файл. Максимальный размер — 25 МБ.'
    input.value = ''
    return
  }
  const payload = await response.json() as { attachment: { path: string; name: string; size: number; type: string } }
  pendingAttachment.value = payload.attachment
  input.value = ''
}

function removePendingAttachment() {
  pendingAttachment.value = null
  if (attachmentInput.value) attachmentInput.value.value = ''
}

function formatFileSize(size: number) {
  if (!size) return ''
  if (size < 1024) return `${size} Б`
  if (size < 1024 * 1024) return `${Math.round(size / 1024)} КБ`
  return `${(size / 1024 / 1024).toFixed(1)} МБ`
}

function startEditing(message: Message) {
  if (!message.id || !message.own) return
  editingMessageId.value = message.id
  messageText.value = message.text
  messageError.value = ''
}

function cancelEditing() {
  editingMessageId.value = null
  messageText.value = ''
}

async function editMessage() {
  const message = messages.value.find((item) => item.id === editingMessageId.value)
  const token = sessionStorage.getItem('art-token')
  if (!message || !token || !messageText.value.trim()) return
  const response = await fetch(`/api/messages/${message.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ text: messageText.value.trim() }) }).catch(() => null)
  const payload = response ? await response.json().catch(() => ({})) as { message?: Message; error?: string } : {}
  if (!response?.ok || !payload.message) { messageError.value = payload.error || 'Не удалось изменить сообщение'; return }
  Object.assign(message, payload.message, { own: true })
  cancelEditing()
}

async function togglePin(message: Message) {
  if (!message.id) return
  const token = sessionStorage.getItem('art-token')
  const response = await fetch(`/api/messages/${message.id}/pin`, { method: 'POST', headers: { Authorization: `Bearer ${token || ''}` } }).catch(() => null)
  if (!response?.ok) { messageError.value = 'Закреплять сообщения может только владелец'; return }
  const payload = await response.json() as { pinned: boolean }
  message.pinned = payload.pinned ? 1 : 0
  pinnedMessages.value = messages.value.filter((item) => item.pinned)
}

async function deleteMessage(message: Message) {
  if (!message.id) return
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/messages/${message.id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) { messageError.value = 'Не удалось удалить сообщение'; return }
  messages.value = messages.value.filter((item) => item.id !== message.id)
  pinnedMessages.value = pinnedMessages.value.filter((item) => item.id !== message.id)
  selectedMessageId.value = null
}

async function deleteChat() {
  if (!selectedChat.value) return
  const chat = selectedChat.value
  const kind = chat.kind === 'channel' ? 'канал' : chat.kind === 'group' ? 'группу' : 'чат'
  if (!window.confirm(`Удалить ${kind} «${chat.name}» и всю историю сообщений?`)) return
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/chats/${chat.id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) { chatEditError.value = 'Удалить чат может только владелец или администратор'; return }
  chats.value = chats.value.filter((item) => item.id !== chat.id)
  selectedChatId.value = null
  messages.value = []
  pinnedMessages.value = []
  chatMenuOpen.value = false
}

function addEmoji(emoji: string) {
  messageText.value += emoji
  showEmojiPicker.value = false
}

function scrollToMessage(messageId?: number) {
  if (!messageId) return
  document.getElementById(`message-${messageId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

function openChatMenu() {
  chatMenuOpen.value = !chatMenuOpen.value
  if (!chatMenuOpen.value) return
  chatName.value = selectedChat.value?.name || ''
  chatDescription.value = selectedChat.value?.description || ''
  chatSchedule.value = selectedChat.value?.schedule || ''
  chatEditError.value = ''
}

async function saveChatSettings() {
  if (!selectedChat.value || !chatName.value.trim()) {
    chatEditError.value = 'Введите название';
    return
  }
  const token = sessionStorage.getItem('art-token')
  const formData = new FormData()
  formData.append('name', chatName.value.trim())
  formData.append('description', chatDescription.value.slice(0, 160))
  formData.append('schedule', chatSchedule.value.slice(0, 160))
  const file = chatAvatarInput.value?.files?.[0]
  if (file) formData.append('avatar', file)
  const response = await fetch(`/api/chats/${selectedChat.value.id}`, { method: 'PATCH', headers: { Authorization: `Bearer ${token || ''}` }, body: formData }).catch(() => null)
  if (!response?.ok) {
    chatEditError.value = 'Изменять чат может только владелец';
    return
  }
  const payload = await response.json() as { chat: { name: string; description?: string | null; schedule?: string | null; avatar_path?: string | null } }
  const localChat = chats.value.find((chat) => chat.id === selectedChat.value?.id)
  if (localChat) {
    localChat.name = payload.chat.name;
    localChat.description = payload.chat.description || '';
    localChat.schedule = payload.chat.schedule || '';
    localChat.initials = payload.chat.name.slice(0, 2).toUpperCase();
    localChat.avatar_path = payload.chat.avatar_path
  }
  chatMenuOpen.value = false
}

async function resetChatAvatar() {
  if (!selectedChat.value) return
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/chats/${selectedChat.value.id}/avatar`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) { chatEditError.value = 'Не удалось удалить изображение чата'; return }
  const chat = chats.value.find((item) => item.id === selectedChat.value?.id)
  if (chat) chat.avatar_path = null
  chatEditError.value = 'Изображение чата удалено'
}

async function selectChat(chatId: number) {
  selectedChatId.value = chatId
  const chat = chats.value.find((item) => item.id === chatId)
  if (chat) chat.unread_count = 0
  messages.value = []
  pinnedMessages.value = []
  messageError.value = ''
  attachmentError.value = ''
  pendingAttachment.value = null
  const token = sessionStorage.getItem('art-token')
  if (!token) return
  await fetch(`/api/chats/${chatId}/read`, { method: 'POST', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  const response = await fetch(`/api/chats/${chatId}/messages`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) {
    messageError.value = 'Не удалось загрузить сообщения';
    return
  }
  const payload = await response.json() as { messages: Message[]; pinnedMessages?: Message[] }
  const ownUserId = currentUserIdFromToken(token)
  messages.value = payload.messages.map((message) => ({
    ...message, own: message.author_id === ownUserId
  }))
  pinnedMessages.value = (payload.pinnedMessages || []).map((message) => ({
    ...message, own: message.author_id === ownUserId
  }))
  scrollMessagesToBottom()
}

function openAvatarPicker() {
  avatarInput.value?.click()
}

async function uploadAvatar(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  const token = sessionStorage.getItem('art-token')
  if (!file || !token) return
  const formData = new FormData()
  formData.append('avatar', file)
  const response = await fetch('/api/me/avatar', { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: formData }).catch(() => null)
  if (!response?.ok) return
  const payload = await response.json() as { user: { name: string; email: string; role: string; avatarPath?: string | null } }
  sessionStorage.setItem('art-user', JSON.stringify(payload.user))
  userAvatarPath.value = payload.user.avatarPath || ''
  profileNotice.value = 'Фотография профиля сохранена'
}

function openCreation(type: 'chat' | 'group' | 'channel') {
  clount_cl.value = 0
  isMenuOpen.value = false
  selectedUserIds.value = []
  creationName.value = ''
  creationError.value = ''
  userSearch.value = ''
  creationType.value = type
  const token = sessionStorage.getItem('art-token')
  if (token) {
    usersLoading.value = true
    void fetch('/api/users', { headers: { Authorization: `Bearer ${token}` } }).then(async (response) => {
      const payload = await response.json().catch(() => ({})) as { users?: User[]; error?: string }
      if (response.ok) users.value = payload.users || []
      else creationError.value = payload.error || 'Не удалось загрузить пользователей'
    }).catch(() => { creationError.value = 'Не удалось подключиться к API' }).finally(() => { usersLoading.value = false })
  } else creationError.value = 'Войдите в аккаунт, чтобы выбрать пользователей'
}

async function saveProfile() {
  profileNotice.value = ''
  const token = sessionStorage.getItem('art-token')
  if (!token || userName.value === 'Гость') { profileNotice.value = 'Войдите в аккаунт, чтобы сохранять профиль'; return }
  const response = await fetch('/api/me', { method: 'PATCH', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ name: userNickname.value }) }).catch(() => null)
  if (!response?.ok) { profileNotice.value = 'Не удалось сохранить профиль'; return }
  const payload = await response.json() as { user: { name: string; email: string; role: string } }
  userName.value = payload.user.name
  userNickname.value = payload.user.name
  userEmail.value = payload.user.email
  sessionStorage.setItem('art-user', JSON.stringify(payload.user))
  profileNotice.value = 'Профиль сохранён'
}

async function logout() {
  const token = sessionStorage.getItem('art-token')
  if (token) await fetch('/api/auth/logout', { method: 'POST', headers: { Authorization: `Bearer ${token}` } }).catch(() => undefined)
  sessionStorage.removeItem('art-token')
  sessionStorage.removeItem('art-user')
  sessionStorage.removeItem('messenger-user-mode')
  window.location.href = '/'
}

function toggleUser(userId: number) {
  selectedUserIds.value = selectedUserIds.value.includes(userId) ? selectedUserIds.value.filter((id) => id !== userId) : [...selectedUserIds.value, userId]
}

async function createChat() {
  creationError.value = ''
  if (!selectedUserIds.value.length) { creationError.value = 'Выберите хотя бы одного пользователя'; return }
  if (creationType.value !== 'chat' && !creationName.value.trim()) { creationError.value = 'Введите название'; return }
  const token = sessionStorage.getItem('art-token')
  if (!token) { creationError.value = 'Нужно войти в аккаунт'; return }
  const type = creationType.value === 'chat' ? 'private' : creationType.value
  const response = await fetch('/api/chats', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ type, name: creationName.value.trim() || null, memberIds: [0, ...selectedUserIds.value] }) }).catch(() => null)
  const payload = response ? await response.json().catch(() => ({})) as { chat?: { id: number; name: string | null; type: string; created_by?: number; member_role?: string; avatar_path?: string | null; description?: string | null; schedule?: string | null }; error?: string } : {}
  if (!response?.ok || !payload?.chat) {
    creationError.value = payload?.error || 'Не удалось создать чат';
    return
  }
  const chat = payload.chat
  if (!chats.value.some((item) => item.id === chat.id)) {
    chats.value.unshift({ id: chat.id, name: chat.name || 'Личный чат', preview: '', time: 'сейчас', initials: (chat.name || 'Ч').slice(0, 2).toUpperCase(), kind: chat.type === 'private' ? 'chat' : chat.type as Chat['kind'], created_by: chat.created_by, member_role: chat.member_role, avatar_path: chat.avatar_path, description: chat.description, schedule: chat.schedule })
  }
  selectedChatId.value = chat.id
  creationType.value = ''
}
</script>

<template>
  <main class="home">
    <aside class="sidebar" :class="{ opened: isMenuOpen }">
      <header class="sidebar-header">
        <a class="brand" href="#/">
          <span class="brand-mark">А</span>
          <span>ART</span>
        </a>
        <button class="dots-button" aria-label="Открыть меню" @click="isMenuOpen = !isMenuOpen">•••</button>
      </header>

      <template v-if="!isMenuOpen">
        <section class="current-user">
          <img v-if="userAvatarPath" class="avatar user-avatar profile-avatar-image" :src="userAvatarPath"
            alt="Аватар"><span v-else class="avatar user-avatar">{{ userName.slice(0, 1) }}</span>
          <span>
            <strong>{{ userName }}</strong>
            <small>
              <i></i> В сети</small>
          </span>
        </section>
        <label class="search-field">
          <span>⌕</span>
          <input v-model="search" type="search" placeholder="Поиск чатов...">
        </label>
        <section class="create-actions">
          <button @click="openCreation('chat')"><span>＋</span> Чат</button>
          <button @click="openCreation('group')">
            <span>♧</span> Группа</button>
          <button @click="openCreation('channel')"><span>▣</span> Канал</button>
        </section>
        <div class="section-heading">
          <span>МОИ ЧАТЫ</span>
          <span>{{ visibleChats.length }}</span>
        </div>
        <nav class="chat-list" tabindex="0">
          <button v-for="chat in visibleChats" :key="chat.id" class="chat-row"
            :class="{ active: selectedChatId === chat.id }" @click="selectChat(chat.id)"><span
              class="avatar chat-avatar">{{ chat.initials }}</span><span class="chat-row-content"><strong>{{ chat.name
              }}</strong><small>{{ chat.preview }}</small></span><span class="chat-meta"><time>{{ chat.time
                }}</time><b v-if="chat.unread_count" class="unread-badge">{{ chat.unread_count > 99 ? '99+' :
                  chat.unread_count }}</b></span></button>
          <div v-if="!visibleChats.length" class="empty-list">
            <span>⌁</span>
            <strong>Чатов пока нет</strong>
            <small>Создайте первый чат через кнопки выше</small>
          </div>
        </nav>
      </template>

      <section v-else class="profile-menu">
        <div class="profile-menu-title">
          <strong>Профиль и настройки</strong>
          <small>Личные данные аккаунта</small>
        </div>
        <div class="profile-photo">
          <img v-if="userAvatarPath" class="avatar user-avatar profile-avatar-image" :src="userAvatarPath"
            alt="Аватар"><span v-else class="avatar user-avatar">{{ userName.slice(0, 1) }}</span>
          <button @click="openAvatarPicker">Изменить изображение</button>
          <input ref="avatarInput" type="file" accept="image/*" @change="uploadAvatar">
        </div>
        <label class="profile-field">Ник
          <input v-model="userNickname">
        </label>
        <label class="profile-field">Учебная почта
          <input :value="userName === 'Гость' ? 'Гостевой режим' : userEmail" readonly>
        </label>
        <button class="save-profile" @click="saveProfile">Сохранить профиль</button>
        <p v-if="profileNotice" class="profile-notice" role="status">{{ profileNotice }}</p>
        <div class="profile-menu-links">
          <button v-if="clount_cl >= 20" @click="$router.push('/admin-panel')">▣ Админ-панель</button>
          <button @click="clount_cl++">Версия 1.1.5</button>
          <button @click="clount_cl = 0; logout()">↪ Выйти</button>
        </div>
      </section>
    </aside>

    <section class="conversation">
      <header class="conversation-header" v-if="selectedChat">
        <span class="avatar header-avatar">{{ selectedChat.initials }}</span>
        <span v-if="!isMessageSearchOpen"><strong>{{ selectedChat.name }}</strong>
          <small class="chat-description">{{ selectedChat.description || (selectedChat.kind === 'channel' ? (isChatAdmin
            ?
            'Канал · публикация администраторов' : 'Канал · писать могут владелец и администраторы') : '') }}</small>
          <small v-if="selectedChat.schedule" class="chat-schedule">Расписание: {{ selectedChat.schedule }}</small>
        </span>
        <div v-else class="header-search">
          <input v-model="messageSearch" autofocus placeholder="Поиск в сообщениях...">
          <!-- <button aria-label="Закрыть поиск" @click="isMessageSearchOpen = false; messageSearch = ''">×</button> -->
        </div>
        <div class="conversation-tools">
          <button v-if="!isMessageSearchOpen" aria-label="Поиск по сообщениям"
            @click="isMessageSearchOpen = true">⌕</button>
          <button v-if="isMessageSearchOpen" aria-label="Закрыть поиск"
            @click="isMessageSearchOpen = false; messageSearch = ''">×</button>
          <button @click="openChatMenu">•••</button>
          <div v-if="chatMenuOpen" class="chat-menu">
            <strong>Настройки чата</strong><label>Название<input v-model="chatName"
                :placeholder="selectedChat.name"></label>
            <label v-if="isChatAdmin || isAdmin">Описание<textarea v-model="chatDescription" maxlength="160"
                placeholder="Описание, которое участники увидят под названием"></textarea></label>
            <label class="chat-avatar-picker">Изображение<input ref="chatAvatarInput" type="file"
                accept="image/*"></label>
            <p v-if="chatEditError">{{ chatEditError }}</p>
            <button v-if="selectedChat.created_by === currentUserId" class="chat-avatar-reset"
              @click="resetChatAvatar">Удалить изображение</button>
            <button v-if="selectedChat.created_by === currentUserId || isAdmin" class="chat-delete-button"
              @click="deleteChat">Удалить чат</button>
            <button
              @click="chatName = selectedChat?.name || ''; chatDescription = selectedChat?.description || ''; chatEditError = ''">Сбросить</button>
            <button class="chat-menu-save" @click="saveChatSettings">Сохранить</button>
          </div>
        </div>
      </header>
      <div v-if="selectedChat && pinnedMessages.length" class="pinned-strip"><span>📌 Закреплено</span><button
          v-for="pinned in pinnedMessages" :key="pinned.id" @click="scrollToMessage(pinned.id)">{{ pinned.text || '📎Файл'
          }}</button>
      </div>
      <div v-if="selectedChat" ref="messagesContainer" class="messages" @click.self="selectedMessageId = null">
        <div v-if="!visibleMessages.length" class="message-placeholder"><span>◌</span>
          <h2>{{ messageSearch ? 'Совпадений нет' : 'Переписка пока пустая' }}</h2>
          <p>{{ messageSearch ? 'Измените запрос поиска.' : 'Напишите первое сообщение.' }}</p>
        </div>
        <template v-for="(message, index) in visibleMessages" :key="message.id || message.created_at">
          <div
            v-if="index === 0 || messageDay(message.created_at) !== messageDay(visibleMessages[index - 1]?.created_at || message.created_at)"
            class="message-day">{{ messageDay(message.created_at) }}</div>
          <div :id="`message-${message.id}`" class="message-wrap"
            :class="{ 'is-selected': selectedMessageId === message.id }"
            @click="selectedMessageId = message.id || null">
            <div class="message" :class="{ own: message.own }">
              <span v-if="!message.own" class="message-author">{{ message.author_name || 'Пользователь' }}</span>
              <p v-if="message.text || message.deleted">{{ message.text || 'Сообщение удалено' }}</p>
              <div v-if="message.attachments?.length" class="message-attachments">
                <template v-for="file in message.attachments" :key="file.path">
                  <a v-if="file.type?.startsWith('image/')" :href="file.path" target="_blank" rel="noopener"
                    class="image-attachment">
                    <img :src="file.path" :alt="file.name">
                  </a>
                  <a v-else :href="file.path" target="_blank" rel="noopener" :download="file.name"
                    class="file-attachment">
                    <span class="file-icon">📎</span>
                    <span class="file-info"><strong>{{ file.name }}</strong><small>{{ formatFileSize(file.size)
                        }}</small></span>
                  </a>
                </template>
              </div>
              <span v-if="message.deleted" class="edited-label">удалено</span>
              <span v-else-if="message.edited" class="edited-label">изменено</span>
              <span v-if="message.pinned" class="pinned-label">📌 Закреплено</span>
              <time>{{ messageTime(message.created_at) }}</time>
            </div>
            <div v-if="selectedMessageId === message.id" class="message-actions">
              <button v-if="message.own" class="pin-button" @click.stop="startEditing(message)">Изменить</button>
              <button v-if="message.own || canManageSelectedChat" class="pin-button"
                @click.stop="deleteMessage(message)">Удалить</button>
              <button v-if="selectedChat.kind === 'chat' || canManageSelectedChat" class="pin-button"
                @click.stop="togglePin(message)">{{ message.pinned ? 'Открепить' : 'Закрепить' }}</button>
            </div>
          </div>
        </template>
      </div>
      <div v-else class="message-placeholder">
        <span>▱</span>
        <h2>Выберите чат</h2>
        <p>Выберите чат из списка или создайте новый.</p>
      </div>
      <p v-if="messageError" class="message-error">{{ messageError }}</p>
      <form class="composer" @submit.prevent="sendMessage">
        <span v-if="editingMessageId" class="editing-label">Редактирование <button type="button"
            @click="cancelEditing">×</button></span>
        <button type="button" class="attach-button" aria-label="Прикрепить файл"
          :disabled="!canWriteSelectedChat || attachmentUploading" @click="openAttachmentPicker">{{ attachmentUploading
            ?
          '…' : '📎' }}</button>
        <input ref="attachmentInput" class="attachment-input" type="file"
          accept="image/*,.pdf,.doc,.docx,.txt,.zip,.rar" @change="uploadAttachment">
        <div v-if="pendingAttachment || attachmentError" class="pending-attachment">
          <template v-if="pendingAttachment">
            <img v-if="pendingAttachment.type.startsWith('image/')" :src="pendingAttachment.path"
              :alt="pendingAttachment.name">
            <span class="pending-name">📎 {{ pendingAttachment.name }}
              <small>{{ formatFileSize(pendingAttachment.size) }}</small></span>
            <button type="button" aria-label="Убрать файл" @click="removePendingAttachment">×</button>
          </template>
          <span v-else class="attachment-error">{{ attachmentError }}</span>
        </div>
        <input v-model="messageText" :disabled="!canWriteSelectedChat"
          :placeholder="!canWriteSelectedChat ? 'Писать могут владелец и администраторы канала' : editingMessageId ? 'Изменить сообщение...' : 'Написать сообщение...'">
        <div class="emoji-wrap"><button type="button" aria-label="Стикеры" :disabled="!canWriteSelectedChat"
            @click="showEmojiPicker = !showEmojiPicker">☺</button>
          <div v-if="showEmojiPicker" class="emoji-picker"><button type="button"
              @click="addEmoji('😀')">😀</button><button type="button" @click="addEmoji('😂')">😂</button><button
              type="button" @click="addEmoji('👍')">👍</button><button type="button"
              @click="addEmoji('❤️')">❤️</button><button type="button" @click="addEmoji('🎓')">🎓</button></div>
        </div>
        <button class="send-button" type="submit" :disabled="!canWriteSelectedChat">{{
          editingMessageId ? '✓' : '↑' }}</button>
      </form>
    </section>

    <div v-if="creationType" class="modal-layer" @click.self="creationType = ''">
      <section class="creation-modal">
        <button class="close-modal" @click="creationType = ''">×</button>
        <span class="modal-icon">{{ creationType === 'channel' ? '▣' : creationType === 'group' ? '♧' : '＋' }}</span>
        <h2>{{ creationType === 'channel' ? 'Создать канал' : creationType === 'group' ? 'Создать группу' : 'Создать чат' }}
        </h2>
        <p>{{ creationType === 'channel' ? 'Канал дисциплины доступен преподавателям.' : creationType === 'group' ?
          'Общая группа для учеников.' : 'Выберите пользователя для личной переписки.' }}</p>
        <div v-if="creationType !== 'chat'" class="modal-fields">
          <label>Название<input v-model="creationName"
              :placeholder="creationType === 'channel' ? 'Название дисциплины' : 'Название группы'"></label>
        </div>
        <div class="modal-users">
          <label class="users-search">
            <span>⌕</span>
            <input v-model="userSearch" placeholder="Поиск по имени или почте..."></label>
          <p v-if="usersLoading" class="empty-modal">Загрузка пользователей...</p>
          <label v-for="user in visibleUsers" :key="user.id" class="modal-user"
            :class="{ selected: selectedUserIds.includes(user.id) }">
            <input type="checkbox" :checked="selectedUserIds.includes(user.id)" @change="toggleUser(user.id)">
            <span class="modal-user-avatar">{{ (user.name || user.email).slice(0, 1).toUpperCase() }}</span>
            <span>
              <strong>{{ user.name || 'Без имени' }}</strong>
              <small>{{ user.email }} · {{ user.role }}</small>
            </span>
          </label>
          <p v-if="!usersLoading && !visibleUsers.length" class="empty-modal">Подходящих пользователей нет.</p>
        </div>
        <p v-if="creationError" class="creation-error">{{ creationError }}</p>
        <button class="primary-button" @click="createChat">Создать</button>
      </section>
    </div>
  </main>
</template>

<style scoped>
.home {
  --bg: #080d1d;
  --surface: #0d1429;
  --surface-2: #111a32;
  --border: #202b49;
  --text: #eef2ff;
  --muted: #8290b5;
  display: grid;
  grid-template-columns: 350px minmax(0, 1fr);
  height: 100vh;
  min-height: 640px;
  background: var(--bg);
  color: var(--text);
  font-family: Inter, system-ui, sans-serif
}

.sidebar {
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border-right: 1px solid var(--border);
  min-width: 0;
  min-height: 0;
  height: 100dvh;
  overflow: hidden
}

.sidebar-header {
  height: 78px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  border-bottom: 1px solid var(--border)
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text);
  text-decoration: none;
  font-size: 21px;
  font-weight: 750;
  letter-spacing: -.7px
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 35px;
  height: 35px;
  border-radius: 11px;
  background: linear-gradient(145deg, #5c72ff, #1726ad);
  font-size: 24px
}

.brand span span {
  color: #8292ff
}

.dots-button {
  border: 0;
  background: none;
  color: #8290b5;
  font-size: 18px;
  letter-spacing: 2px;
  cursor: pointer
}

.current-user {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 22px 24px 18px
}

.avatar {
  display: grid;
  place-items: center;
  border-radius: 50%;
  color: #fff;
  font-weight: 700
}

.user-avatar {
  width: 42px;
  height: 42px;
  background: linear-gradient(145deg, #5f78eb, #273baf);
  font-size: 14px
}

.current-user strong,
.current-user small {
  display: block
}

.current-user strong {
  font-size: 13px
}

.current-user small {
  margin-top: 5px;
  color: #52d29d;
  font-size: 10px
}

.current-user small i {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #52d29d;
  margin-right: 5px
}

.search-field {
  height: 42px;
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 0 18px 15px;
  padding: 0 12px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: #080e20;
  color: #7281a8
}

.search-field input {
  width: 100%;
  border: 0;
  outline: 0;
  background: none;
  color: var(--text);
  font: 12px Inter
}

.create-actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  padding: 0 18px 19px;
  border-bottom: 1px solid var(--border)
}

.create-actions button {
  height: 37px;
  border: 1px solid #2a3760;
  border-radius: 8px;
  background: #111b3b;
  color: #a7b6ff;
  font: 10px Inter;
  cursor: pointer
}

.create-actions button:hover {
  background: #1726ad;
  color: #fff
}

.create-actions button span {
  display: block;
  margin-bottom: 2px;
  font-size: 15px
}

.section-heading {
  display: flex;
  justify-content: space-between;
  padding: 19px 24px 9px;
  color: #69789e;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 1.2px
}

.chat-list {
  flex: 1 1 auto;
  min-height: 0;
  height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
  padding: 0 12px
}

.message-day {
  align-self: center;
  margin: 10px 0 16px;
  padding: 5px 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: #111b34;
  color: #8290b5;
  font-size: 10px
}

.chat-row {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 12px;
  border: 0;
  border-radius: 10px;
  background: none;
  color: var(--text);
  text-align: left;
  cursor: pointer
}

.chat-row:hover,
.chat-row.active {
  background: #151f3c
}

.chat-avatar {
  width: 40px;
  height: 40px;
  background: linear-gradient(145deg, #6477e9, #2e43af);
  font-size: 10px;
  flex: none
}

.chat-row-content {
  min-width: 0;
  flex: 1
}

.chat-row-content strong,
.chat-row-content small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap
}

.chat-row-content strong {
  font-size: 12px
}

.chat-row-content small {
  margin-top: 5px;
  color: var(--muted);
  font-size: 10px
}

.chat-row time {
  color: #6e7d9e;
  font-size: 9px
}

.chat-meta {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 5px;
  flex: none
}

.unread-badge {
  display: grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: #536be5;
  color: #fff;
  font-size: 9px;
  font-weight: 700
}

.empty-list {
  display: grid;
  justify-items: center;
  gap: 7px;
  margin: 55px 20px;
  color: #7280a3;
  text-align: center
}

.empty-list span {
  font-size: 36px;
  color: #5f72ed
}

.empty-list strong {
  font-size: 12px;
  color: #aab5d3
}

.empty-list small {
  font-size: 10px;
  line-height: 1.5
}

.profile-menu {
  padding: 27px 24px
}

.profile-menu-title strong,
.profile-menu-title small {
  display: block
}

.profile-menu-title strong {
  font-size: 16px
}

.profile-menu-title small {
  margin-top: 6px;
  color: var(--muted);
  font-size: 11px
}

.profile-photo {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 28px 0 20px
}

.profile-photo button {
  border: 0;
  background: none;
  color: #93a4ff;
  font: 11px Inter;
  cursor: pointer
}

.profile-photo input {
  display: none
}

.profile-field {
  display: block;
  margin: 14px 0;
  color: #8998bd;
  font-size: 10px
}

.profile-field input {
  display: block;
  width: 100%;
  height: 40px;
  margin-top: 7px;
  padding: 0 11px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #080e20;
  color: var(--text);
  font: 11px Inter
}

.save-profile,
.profile-menu-links button {
  width: 100%;
  height: 39px;
  border: 0;
  border-radius: 8px;
  background: #1726ad;
  color: #fff;
  font: 11px Inter;
  cursor: pointer
}

.profile-menu-links {
  display: grid;
  gap: 5px;
  margin-top: 25px;
  padding-top: 18px;
  border-top: 1px solid var(--border)
}

.profile-menu-links button {
  background: none;
  color: #93a0c2;
  text-align: left
}

.profile-menu-links button:hover {
  background: #151f3c
}

.conversation {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100dvh;
  overflow: hidden;
  background: #0a1021
}

.conversation-header {
  height: 78px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 34px;
  border-bottom: 1px solid var(--border);
  background: #0d1429
}

.conversation-header strong,
.conversation-header small {
  display: block
}

.conversation-header strong {
  font-size: 14px
}

.conversation-header small {
  margin-top: 5px;
  color: var(--muted);
  font-size: 10px
}

.header-avatar {
  width: 40px;
  height: 40px;
  background: #3248bb;
  font-size: 10px
}

.empty-header {
  color: #8998b9;
  font-size: 13px
}

.conversation-tools {
  display: flex;
  gap: 8px;
  margin-left: auto
}

.conversation-tools button {
  width: 34px;
  height: 34px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #111a32;
  color: #91a0c0;
  cursor: pointer
}

.message-placeholder {
  display: grid;
  place-items: center;
  align-content: center;
  flex: 1;
  text-align: center;
  color: #7180a3
}

.message-placeholder span {
  font-size: 55px;
  color: #556be4
}

.message-placeholder h2 {
  margin: 17px 0 7px;
  color: #c1c9df;
  font-size: 18px
}

.message-placeholder p {
  margin: 0;
  font-size: 11px
}

.composer {
  position: relative;
  flex: 0 0 78px;
  min-height: 78px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 78px;
  padding: 16px 34px;
  border-top: 1px solid var(--border);
  background: #0d1429
}

.composer input {
  height: 44px;
  flex: 1;
  border: 1px solid var(--border);
  border-radius: 9px;
  outline: 0;
  padding: 0 14px;
  background: #080e20;
  color: var(--text);
  font: 11px Inter
}

.composer>button {
  display: grid;
  place-items: center;
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  border: 0;
  border-radius: 9px;
  background: none;
  color: #8290b5;
  font-size: 21px;
  cursor: pointer
}

.composer .emoji-wrap>button {
  width: 38px;
  height: 38px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: #111a32;
  color: #c3ccee;
  transition: background .15s, border-color .15s, color .15s;
}

.composer .emoji-wrap>button:hover:not(:disabled) {
  border-color: #465bb9;
  background: #19264a;
  color: #fff;
}

.composer .emoji-wrap>button:disabled {
  cursor: not-allowed;
  opacity: .38;
}

.send-button {
  width: 39px;
  height: 39px;
  border-radius: 9px !important;
  background: #1726ad !important;
  color: #fff !important
}

.send-button:disabled {
  opacity: .4
}

.attachment-input {
  display: none !important
}

.attach-button:disabled {
  opacity: .4;
  cursor: not-allowed
}

.pending-attachment {
  position: absolute;
  left: 34px;
  right: 34px;
  bottom: 76px;
  z-index: 5;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: #111a32;
  box-shadow: 0 8px 25px #0008;
  color: #c3ccee;
  font-size: 10px
}

.pending-attachment img {
  width: 32px;
  height: 32px;
  object-fit: cover;
  border-radius: 6px
}

.pending-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap
}

.pending-attachment>button {
  margin-left: auto;
  border: 0;
  background: none;
  color: #91a0c0;
  font-size: 16px;
  cursor: pointer
}

.attachment-error {
  color: #ff8f9f
}

.message-attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px
}

.image-attachment img {
  display: block;
  max-width: 260px;
  max-height: 200px;
  border-radius: 8px
}

.file-attachment {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid #2a3758;
  border-radius: 8px;
  background: #101a32;
  color: #dbe3ff;
  text-decoration: none
}

.file-icon {
  font-size: 16px
}

.file-info {
  display: flex;
  flex-direction: column;
  gap: 2px
}

.file-info strong {
  font-size: 10px;
  font-weight: 500
}

.file-info small {
  color: #8290b5;
  font-size: 9px
}

.modal-layer {
  position: fixed;
  inset: 0;
  z-index: 5;
  display: grid;
  place-items: center;
  background: #020614b8;
  backdrop-filter: blur(6px)
}

.creation-modal {
  position: relative;
  width: min(450px, calc(100% - 32px));
  padding: 32px;
  border: 1px solid var(--border);
  border-radius: 15px;
  background: #101a32;
  box-shadow: 0 25px 80px #0008
}

.close-modal {
  position: absolute;
  top: 14px;
  right: 18px;
  border: 0;
  background: none;
  color: #7f8dae;
  font-size: 24px;
  cursor: pointer
}

.modal-icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: #1726ad;
  color: #fff;
  font-size: 21px
}

.creation-modal h2 {
  margin: 19px 0 8px;
  font-size: 21px
}

.creation-modal>p {
  margin: 0 0 23px;
  color: #8795b6;
  font-size: 12px;
  line-height: 1.6
}

.empty-modal {
  padding: 15px;
  border: 1px solid var(--border);
  border-radius: 8px;
  color: #8493b4;
  font-size: 11px
}

.modal-fields {
  display: grid;
  gap: 13px
}

.modal-fields label {
  color: #95a2c0;
  font-size: 10px
}

.modal-fields input,
.modal-fields select {
  display: block;
  width: 100%;
  height: 42px;
  margin-top: 7px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #080e20;
  color: var(--text);
  padding: 0 11px;
  font: 11px Inter
}

.primary-button {
  width: 100%;
  height: 43px;
  margin-top: 18px;
  border: 0;
  border-radius: 8px;
  background: #1726ad;
  color: #fff;
  font: 600 11px Inter;
  cursor: pointer
}

@media(max-width:760px) {
  .home {
    grid-template-columns: 1fr
  }

  .sidebar {
    display: none
  }

  .sidebar.opened {
    display: flex;
    position: fixed;
    inset: 0;
    z-index: 4;
    width: min(350px, 100%);
    box-shadow: 15px 0 50px #0008
  }

  .conversation-header {
    padding: 0 18px
  }

  .composer {
    padding: 15px 18px
  }
}

.users-search {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  margin-bottom: 10px;
  padding: 0 11px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #080e20;
  color: #8290b5
}

.users-search input {
  width: 100%;
  border: 0;
  outline: 0;
  background: none;
  color: var(--text);
  font: 11px Inter
}

.modal-users {
  max-height: 260px;
  overflow: auto;
  margin-top: 15px;
  padding: 8px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: #080e20
}

.modal-user {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px;
  border-radius: 7px;
  color: var(--text);
  cursor: pointer
}

.modal-user:hover,
.modal-user.selected {
  background: #17264a
}

.modal-user input {
  accent-color: #536cff
}

.modal-user-avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #3048b8;
  color: #fff;
  font-size: 11px;
  font-weight: 700
}

.modal-user strong,
.modal-user small {
  display: block
}

.modal-user strong {
  font-size: 11px
}

.modal-user small {
  margin-top: 3px;
  color: #8290b5;
  font-size: 9px
}

.creation-error {
  margin: 10px 0 0;
  color: #ff8f9f;
  font-size: 11px
}

.profile-notice {
  margin: 8px 0 0;
  color: #63d5a5;
  font-size: 10px
}

.chat-delete-button {
  display: block !important;
  width: 100%;
  margin-top: 8px;
  color: #ff9aa8 !important
}

.emoji-wrap {
  position: relative;
  display: flex
}

.emoji-picker {
  position: absolute;
  right: 0;
  bottom: 44px;
  z-index: 8;
  display: flex;
  gap: 4px;
  padding: 8px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: #111b34;
  box-shadow: 0 8px 25px #0008
}

.emoji-picker button {
  width: 30px !important;
  height: 30px !important;
  border: 0 !important;
  background: none !important;
  font-size: 16px !important;
  cursor: pointer
}

.chat-list {
  flex: 1 1 auto;
  height: 0;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain
}

.chat-avatar-picker {
  display: flex !important;
  flex-direction: column;
  gap: 7px;
  margin: 10px 0;
  padding: 10px;
  border: 1px dashed #45557e;
  border-radius: 8px;
  color: #a7b5d6 !important;
  cursor: pointer
}

.chat-avatar-picker input {
  display: block !important;
  width: 100%;
  height: auto !important;
  margin: 0 !important;
  padding: 0 !important;
  border: 0 !important;
  color: #8290b5
}

.chat-menu>button {
  display: block !important;
  margin: 8px 0 0
}

.profile-menu-links button {
  background: none !important
}

.profile-photo input {
  display: none
}

.messages {
  flex: 1 1 0;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior-y: contain;
  scrollbar-gutter: stable;
  padding: 28px clamp(22px, 7vw, 100px)
}

.message {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 75%;
  margin: 0 0 14px
}

.message.own {
  align-items: flex-end;
  margin-left: auto
}

.message-author {
  color: #8797bd;
  font-size: 10px;
  margin: 0 0 5px
}

.message p {
  margin: 0;
  padding: 10px 13px;
  border-radius: 5px 13px 13px 13px;
  background: #111c36;
  color: #dce4fb;
  font-size: 12px;
  line-height: 1.5
}

.message.own p {
  border-radius: 13px 5px 13px 13px;
  background: #243ec4;
  color: #fff
}

.message time {
  margin-top: 4px;
  color: #6f7e9f;
  font-size: 9px
}

.message-actions {
  display: flex;
  gap: 8px
}

.edited-label {
  margin-top: 4px;
  color: #7382a6;
  font-size: 9px
}

.editing-label {
  position: absolute;
  top: -21px;
  left: 0;
  color: #aab7df;
  font-size: 10px
}

.editing-label button {
  border: 0;
  background: none;
  color: #ff9aa7;
  cursor: pointer
}

.composer {
  position: relative
}

.pinned-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 38px;
  padding: 6px 24px;
  border-bottom: 1px solid var(--border);
  background: #111b34;
  overflow: auto
}

.pinned-strip>span {
  white-space: nowrap;
  color: #e6bd61;
  font-size: 10px
}

.pinned-strip button {
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border: 0;
  border-left: 1px solid #304064;
  background: none;
  color: #b8c5e5;
  padding-left: 9px;
  font: 10px Inter;
  cursor: pointer
}

.message.selected {
  outline: none
}

.message-actions {
  min-height: 18px
}

.home {
  height: 100dvh;
  min-height: 0;
  overflow: hidden
}

.conversation {
  height: 100dvh;
  min-height: 0;
  overflow: hidden
}

.messages {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  min-height: 0;
  max-height: none;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable
}

.message-search {
  position: sticky;
  top: 0;
  z-index: 2;
  display: flex;
  flex: none;
  align-items: center;
  gap: 8px;
  height: 36px;
  margin: -8px 0 18px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #0d1429;
  color: #8594b7
}

.message-search input {
  width: 100%;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--text);
  font: 11px Inter
}

.message-wrap {
  position: relative;
  display: flex;
  flex: none;
  flex-direction: column;
  max-width: 100%;
  margin-bottom: 12px
}

.message-wrap .message {
  max-width: 75%;
  margin: 0
}

.message-wrap .message.own {
  align-self: flex-end
}

.message-actions {
  position: absolute;
  z-index: 3;
  top: -28px;
  right: 10px;
  display: flex;
  gap: 4px;
  padding: 4px 6px;
  border: 1px solid #34436a;
  border-radius: 8px;
  background: #121d38;
  box-shadow: 0 6px 20px #0007
}

.message-wrap:not(.is-selected) .message-actions {
  display: none
}

.message-actions .pin-button {
  margin: 0;
  padding: 5px 7px;
  border-radius: 5px
}

.message-actions .pin-button:hover {
  background: #263760
}

.message-search+div.message-placeholder {
  flex: 1
}

.message-error {
  flex: none
}

.composer {
  flex: 0 0 78px;
  min-height: 78px
}

.conversation-header,
.pinned-strip {
  flex: none
}

.chat-row {
  user-select: none
}

.chat-avatar-reset {
  color: #ff9aa7 !important
}

.chat-schedule {
  color: #aab8e0 !important;
  font-size: 10px !important
}

.header-search {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0
}

.header-search input {
  width: 100%;
  height: 36px;
  border: 1px solid var(--border);
  border-radius: 8px;
  outline: 0;
  background: #080e20;
  color: var(--text);
  padding: 0 10px;
  font: 11px Inter
}

.header-search button {
  flex: none !important
}

.pin-button {
  border: 0;
  background: none;
  color: #7f91c5;
  font: 9px Inter;
  cursor: pointer;
  margin-top: 4px
}

.pinned-label {
  color: #e6bd61;
  font-size: 9px;
  margin-top: 4px
}

.message-error {
  margin: 0;
  padding: 8px 34px;
  color: #ff8f9f;
  background: #171326;
  font-size: 10px
}

.chat-menu {
  position: absolute;
  right: 0;
  top: 43px;
  z-index: 6;
  width: 240px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: #101a32;
  box-shadow: 0 14px 40px #0008;
  color: var(--text);
  text-align: left
}

.conversation-tools {
  position: relative
}

.chat-menu strong {
  display: block;
  margin-bottom: 12px;
  font-size: 12px
}

.chat-menu label {
  display: block;
  margin: 9px 0;
  color: var(--muted);
  font-size: 10px
}

.chat-menu input {
  display: block;
  width: 100%;
  height: 34px;
  box-sizing: border-box;
  margin-top: 5px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #080e20;
  color: var(--text);
  padding: 0 8px;
  font: 10px Inter
}

.chat-menu textarea {
  display: block;
  width: 100%;
  min-height: 64px;
  box-sizing: border-box;
  margin-top: 5px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: #080e20;
  color: var(--text);
  padding: 8px;
  font: 10px Inter;
  resize: vertical
}

.chat-menu .chat-avatar-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 9px 0;
  padding: 9px;
  border: 1px dashed #45557e;
  border-radius: 8px;
  color: #a7b5d6;
  cursor: pointer
}

.chat-menu .chat-avatar-picker input {
  display: block;
  width: 100%;
  height: auto;
  box-sizing: border-box;
  margin: 0;
  padding: 4px 0;
  border: 0;
  background: transparent;
  color: #8290b5;
  font: 10px Inter
}

.chat-avatar-picker input {
  height: auto;
  border: 0;
  padding: 5px 0
}

.chat-menu p {
  margin: 8px 0;
  color: #ff8f9f;
  font-size: 9px
}

.chat-menu button {
  border: 0;
  background: none;
  color: #91a0c0;
  font: 10px Inter;
  cursor: pointer;
  margin-right: 10px
}

.chat-menu .chat-menu-save {
  display: block;
  width: 100%;
  box-sizing: border-box;
  margin-top: 10px;
  padding: 10px 11px;
  border-radius: 6px;
  background: #1726ad;
  color: #fff;
  text-align: center
}
</style>
