<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

type User = { id: number; email: string; role: string; name: string; avatar_path: string | null; status: string; study_group: string | null }
type Chat = { id: number; name: string | null; type: string; discipline: string | null; study_group: string | null; description?: string | null; schedule?: string | null; avatar_path?: string | null }

const selectedUser = ref<number | null>(null)
const users = ref<User[]>([])
const chats = ref<Chat[]>([])
const error = ref('')
const selectedRole = ref('student')
const adminName = ref('')
const saveError = ref('')
const newPassword = ref('')
const section = ref('')
const sectionData = ref<unknown[]>([])
const chatForm = ref({ type: 'group', name: '', description: '', memberIds: [] as number[], adminIds: [] as number[] })
const adminChatAvatarInput = ref<HTMLInputElement | null>(null)
const editingChatId = ref<number | null>(null)
const chatFormMessage = ref('')
const selectedUserData = computed(() => users.value.find((user) => user.id === selectedUser.value) ?? null)
const isMainAdmin = computed(() => {
  try {
    const user = JSON.parse(sessionStorage.getItem('art-user') || 'null') as { email?: string } | null
    return (user?.email || '').toLowerCase() === 'tarachyovaa@mer.ci.nsu.ru'
  } catch { return false }
})
const roleNames: Record<string, string> = { admin: 'Администратор', student: 'Ученик', teacher: 'Преподаватель' }

async function loadUsers() {
  const token = sessionStorage.getItem('art-token')
  if (!token) {
    error.value = 'Для просмотра пользователей войдите с учётной записью администратора.';
    return
  }
  const response = await fetch('/api/users', { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) {
    error.value = 'Не удалось загрузить пользователей.';
    return
  }
  const payload = await response.json() as { users: User[] }
  users.value = payload.users
}

async function selectUser(user: User) {
  selectedUser.value = user.id
  selectedRole.value = user.role
  adminName.value = user.name || ''
  chats.value = []
  const token = sessionStorage.getItem('art-token')
  if (!token) return
  const response = await fetch(`/api/admin/users/${user.id}/chats`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) return
  const payload = await response.json() as { chats: Chat[] }
  chats.value = payload.chats
}

async function saveUser() {
  if (!selectedUserData.value) return
  const token = sessionStorage.getItem('art-token')
  const response = await fetch(`/api/admin/users/${selectedUserData.value.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token || ''}` }, body: JSON.stringify({ role: selectedRole.value, name: adminName.value }) }).catch(() => null)
  if (!response?.ok) {
    saveError.value = 'Не удалось сохранить изменения';
    return
  }
  const payload = await response.json() as { user: User }
  const index = users.value.findIndex((user) => user.id === payload.user.id)
  if (index >= 0) users.value[index] = payload.user
  saveError.value = ''
}

async function changePassword() {
  if (!selectedUserData.value || newPassword.value.length < 8) { saveError.value = 'Введите новый пароль от 8 символов'; return }
  const token = sessionStorage.getItem('art-token')
  const response = await fetch(`/api/admin/users/${selectedUserData.value.id}/password`, { method: 'PATCH', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token || ''}` }, body: JSON.stringify({ password: newPassword.value }) }).catch(() => null)
  if (!response?.ok) { saveError.value = 'Не удалось изменить пароль'; return }
  newPassword.value = ''
  saveError.value = 'Пароль изменён, старые сессии пользователя закрыты'
}

async function resetPassword() {
  if (!selectedUserData.value) return
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/admin/users/${selectedUserData.value.id}/reset-password`, { method: 'POST', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  saveError.value = response?.ok ? 'Пароль сброшен. Аккаунт сохранён; при следующем входе пользователь задаст новый пароль.' : 'Не удалось сбросить пароль'
}

async function removeUserAvatar() {
  if (!selectedUserData.value) return
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/admin/users/${selectedUserData.value.id}/avatar`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) { saveError.value = 'Не удалось удалить фото профиля'; return }
  selectedUserData.value.avatar_path = null
  saveError.value = 'Фото профиля удалено'
}

async function openAdminSection(name: string) {
  section.value = name
  sectionData.value = []
  const token = sessionStorage.getItem('art-token') || ''
  if (name === 'groups' && selectedUser.value) {
    const response = await fetch(`/api/admin/chats?userId=${selectedUser.value}`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
    if (response?.ok) sectionData.value = (await response.json() as { chats: unknown[] }).chats
  }
}

function toggleChatMember(id: number) {
  chatForm.value.memberIds = chatForm.value.memberIds.includes(id)
    ? chatForm.value.memberIds.filter((item) => item !== id)
    : [...chatForm.value.memberIds, id]
}

function toggleChatAdmin(id: number) {
  chatForm.value.adminIds = chatForm.value.adminIds.includes(id)
    ? chatForm.value.adminIds.filter((item) => item !== id)
    : [...chatForm.value.adminIds, id]
}

async function createAdminChat() {
  chatFormMessage.value = ''
  if (!chatForm.value.name.trim() || !chatForm.value.memberIds.length) {
    chatFormMessage.value = 'Укажите название и выберите участников'
    return
  }
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch('/api/chats', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ ...chatForm.value, name: chatForm.value.name.trim() })
  }).catch(() => null)
  if (!response?.ok) {
    chatFormMessage.value = 'Не удалось создать пространство'
    return
  }
  const payload = await response.json() as { chat: Chat }
  let createdChat = payload.chat
  const file = adminChatAvatarInput.value?.files?.[0]
  if (file) {
    const formData = new FormData()
    formData.append('avatar', file)
    const uploadResponse = await fetch(`/api/chats/${createdChat.id}`, { method: 'PATCH', headers: { Authorization: `Bearer ${token}` }, body: formData }).catch(() => null)
    if (uploadResponse?.ok) createdChat = (await uploadResponse.json() as { chat: Chat }).chat
    if (adminChatAvatarInput.value) adminChatAvatarInput.value.value = ''
  }
  chats.value.unshift(createdChat)
  sectionData.value.unshift(createdChat)
  chatFormMessage.value = 'Пространство создано'
  chatForm.value = { type: 'group', name: '', description: '', memberIds: [], adminIds: [] }
}

async function deleteAdminChat(chat: Chat) {
  if (!window.confirm(`Удалить «${chat.name || 'Личный чат'}» и всю историю?`)) return
  const response = await fetch(`/api/chats/${chat.id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${sessionStorage.getItem('art-token') || ''}` } }).catch(() => null)
  if (!response?.ok) { saveError.value = 'Не удалось удалить пространство'; return }
  chats.value = chats.value.filter((item) => item.id !== chat.id)
  sectionData.value = sectionData.value.filter((item) => (item as Chat).id !== chat.id)
  saveError.value = 'Пространство удалено'
}

async function downloadBackup() {
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch('/api/admin/backup', { headers: { Authorization: `Bearer ${token}` } })
  if (!response.ok) { saveError.value = 'Не удалось создать резервную копию'; return }
  const blob = await response.blob()
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'art-backup.sqlite'
  link.click()
  URL.revokeObjectURL(link.href)
}

onMounted(loadUsers)

async function editAdminChat(chat: Chat) {
  editingChatId.value = chat.id
  chatForm.value = {
    type: chat.type,
    name: chat.name || '',
    description: chat.description || '',
    memberIds: [],
    adminIds: [],
  }
  const token = sessionStorage.getItem('art-token') || ''
  const response = await fetch(`/api/admin/chats/${chat.id}/members`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => null)
  if (!response?.ok) return
  const payload = await response.json() as { members: Array<{ id: number; member_role: string }> }
  chatForm.value.memberIds = payload.members.map((member) => member.id)
  chatForm.value.adminIds = payload.members.filter((member) => member.member_role === 'admin').map((member) => member.id)
  document.querySelector('.admin-create-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function cancelChatEditing() {
  editingChatId.value = null
  chatForm.value = { type: 'group', name: '', description: '', memberIds: [], adminIds: [] }
  chatFormMessage.value = ''
  if (adminChatAvatarInput.value) adminChatAvatarInput.value.value = ''
}

async function saveAdminChatEdits() {
  if (!editingChatId.value) return createAdminChat()
  const token = sessionStorage.getItem('art-token') || ''
  const formData = new FormData()
  formData.append('name', chatForm.value.name.trim())
  formData.append('description', chatForm.value.description.slice(0, 160))
  const file = adminChatAvatarInput.value?.files?.[0]
  if (file) formData.append('avatar', file)
  if (chatForm.value.memberIds.length) formData.append('memberIds', JSON.stringify(chatForm.value.memberIds))
  formData.append('adminIds', JSON.stringify(chatForm.value.adminIds))
  const response = await fetch(`/api/chats/${editingChatId.value}`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  }).catch(() => null)
  if (!response?.ok) {
    chatFormMessage.value = 'Не удалось сохранить пространство'
    return
  }
  const payload = await response.json() as { chat: Chat }
  const chatIndex = chats.value.findIndex((item) => item.id === payload.chat.id)
  if (chatIndex >= 0) chats.value[chatIndex] = payload.chat
  const sectionIndex = sectionData.value.findIndex((item) => (item as Chat).id === payload.chat.id)
  if (sectionIndex >= 0) sectionData.value[sectionIndex] = payload.chat
  editingChatId.value = null
  if (adminChatAvatarInput.value) adminChatAvatarInput.value.value = ''
  chatFormMessage.value = 'Изменения сохранены'
  chatForm.value = { type: 'group', name: '', description: '', memberIds: [], adminIds: [] }
}

async function removeAdminChatIcon(chat: Chat) {
  const response = await fetch(`/api/chats/${chat.id}/avatar`, { method: 'DELETE', headers: { Authorization: `Bearer ${sessionStorage.getItem('art-token') || ''}` } }).catch(() => null)
  if (!response?.ok) { saveError.value = 'Не удалось удалить иконку'; return }
  chat.avatar_path = null
}
</script>

<template>
  <main class="admin-page">
    <header class="admin-header">
      <a class="brand" href="#/chats">
        <span>А</span> ART</a>
      <div class="admin-heading">
        <span>Панель управления</span>
        <small>Пользователи, группы и права доступа</small>
      </div>
      <button class="back-button" @click="$router.push('/chats')">← Вернуться в чаты</button>
    </header>
    <section class="admin-content">
      <div class="admin-grid">
        <section class="panel users-panel">
          <div class="panel-title">
            <div>
              <h2>Пользователи</h2>
              <p>Учётные записи из базы ART</p>
            </div>
          </div>
          <div class="user-search">⌕ <input placeholder="Поиск по имени или почте...">
          </div>
          <button v-for="user in users" :key="user.id" class="user-row" :class="{ active: selectedUser === user.id }"
            @click="selectUser(user)">
            <span class="user-avatar">{{ (user.name || user.email).slice(0, 1).toUpperCase() }}</span>
            <span class="user-data"><b>{{ user.name || 'Без имени' }}</b>
              <small>{{ user.email }}</small>
            </span>
            <span class="role">{{ roleNames[user.role] || user.role }}</span>
            <span class="row-arrow">›</span>
          </button>
          <div v-if="error" class="empty-state">{{ error }}</div>
          <div v-else-if="!users.length" class="empty-state">Пользователей пока нет</div>
        </section>
        <section class="panel details-panel">
          <div class="panel-title">
            <div>
              <h2>Профиль пользователя</h2>
              <p>Информация о выбранном аккаунте</p>
            </div>
          </div>
          <template v-if="selectedUserData">
            <div class="selected-profile">
              <img v-if="selectedUserData.avatar_path" class="large-avatar-image" :src="selectedUserData.avatar_path"
                alt="Фото профиля"><span v-else class="large-avatar">{{ (adminName || selectedUserData.email).slice(0,
                  1).toUpperCase() }}</span>
              <h3>{{ adminName || 'Без имени' }}</h3>
              <p>{{ selectedUserData.email }}</p>
              <span class="role">{{ roleNames[selectedUserData.role] || selectedUserData.role }}</span>
              <button v-if="selectedUserData.avatar_path" class="remove-avatar" @click="removeUserAvatar">Удалить
                фотографию профиля</button>
            </div>
          </template>
          <div v-else class="empty-state">Выберите пользователя</div>
        </section>
      </div>
      <section class="panel admin-create-panel">
        <div class="panel-title">
          <div>
            <h2>{{ editingChatId ? 'Редактировать пространство' : 'Создать пространство' }}</h2>
            <p>{{ editingChatId ? 'Измените название, описание и администраторов' : 'Чат, группа или канал дисциплины'
              }}</p>
          </div>
        </div>
        <div class="admin-create-form">
          <select v-model="chatForm.type">
            <option value="private">Личный чат</option>
            <option value="group">Группа</option>
            <option value="channel">Канал дисциплины</option>
          </select>
          <input v-model="chatForm.name" placeholder="Название">
          <label>Описание<textarea v-model="chatForm.description" maxlength="160"
              placeholder="Описание, которое участники увидят под названием"></textarea></label>
          <label class="chat-avatar-picker">Иконка<input ref="adminChatAvatarInput" type="file"
              accept="image/*"></label>
          <div class="admin-member-list"><label v-for="user in users" :key="user.id"><input type="checkbox"
                :checked="chatForm.memberIds.includes(user.id)" @change="toggleChatMember(user.id)"><span>{{ user.name|| user.email }}</span>
                <input type="checkbox" :disabled="!chatForm.memberIds.includes(user.id)":checked="chatForm.adminIds.includes(user.id)"
                @change="toggleChatAdmin(user.id)"><small>админ</small></label>
          </div>
          <p v-if="chatFormMessage" class="save-error">{{ chatFormMessage }}</p><button class="save-user"
            @click="editingChatId ? saveAdminChatEdits() : createAdminChat()">{{ editingChatId ? 'Сохранить изменения' :
            'Создать' }}</button>
          <button v-if="editingChatId" class="save-user secondary" @click="cancelChatEditing">Отмена</button>
        </div>
      </section>
      <section class="admin-sections">
        <button @click="openAdminSection('groups')">Группы</button>
        <button @click="openAdminSection('access')">Права доступа</button>
        <button @click="downloadBackup">Резервное копирование</button>
      </section>
      <section v-if="section" class="panel admin-section-result">
        <div class="panel-title">
          <div>
            <h2>{{ section === 'groups' ? 'Группы и каналы' : 'Права доступа' }}</h2>
            <p>{{ section === 'access' ? 'Изменяйте данные выбранного пользователя' : section === 'groups' ? 'Чаты и каналы выбранного пользователя' : 'Данные загружаются из базы ART' }}</p>
          </div>
        </div>
        <template v-if="section === 'access'">
          <div v-if="!selectedUserData" class="empty-state">Сначала выберите пользователя</div>
          <div v-else class="access-form">
            <label>Ник пользователя
              <input v-model="adminName" maxlength="80">
            </label>
            <label>Роль
              <select v-model="selectedRole">
                <option value="student">Ученик</option>
                <option value="teacher">Преподаватель</option>
                <option value="admin" :disabled="!isMainAdmin">Администратор</option>
              </select>
            </label>
            <label>Новый пароль пользователя
              <input v-model="newPassword" type="password" placeholder="Минимум 8 символов">
            </label>
            <p v-if="saveError" class="save-error">{{ saveError }}</p>
            <div class="access-actions">
              <button class="save-user" @click="saveUser">Сохранить роль и ник</button>
              <button class="save-user secondary" @click="changePassword">Изменить пароль вручную</button>
              <button class="save-user reset-password" @click="resetPassword">Сбросить пароль при следующем
                входе</button>
            </div>
          </div>
        </template>
        <template v-else-if="section === 'groups'">
          <div v-if="!selectedUserData" class="empty-state">Сначала выберите пользователя</div>
          <div v-else-if="!sectionData.length" class="empty-state">У пользователя нет чатов и каналов</div>
          <div v-for="chat in sectionData as Chat[]" :key="chat.id" class="table-row">
            <strong>{{ chat.name || 'Личный чат' }}</strong>
            <span>{{ chat.type === 'channel' ? 'Канал' : chat.type === 'group' ? 'Группа' : 'Личный чат' }}</span>
            <span>{{ chat.description || chat.discipline || '' }}</span>
            <button class="table-edit" @click="editAdminChat(chat)">Изменить</button><button class="table-delete"
              @click="deleteAdminChat(chat)">Удалить</button>
          </div>
        </template>
        <div v-else class="empty-state">Выберите пользователя для управления правами</div>
      </section>
    </section>
  </main>
</template>

<style scoped>
.admin-page {
  min-height: 100vh;
  background: #080d1d;
  color: #eef2ff;
  font-family: Inter, system-ui, sans-serif
}

.admin-header {
  height: 82px;
  display: flex;
  align-items: center;
  padding: 0 clamp(22px, 5vw, 72px);
  gap: 32px;
  background: #0d1429;
  border-bottom: 1px solid #202b49
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  text-decoration: none;
  color: #eef2ff;
  font-size: 20px;
  font-weight: 750
}

.brand>span {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  color: #fff;
  background: #1726ad;
  font-size: 17px
}

.admin-heading {
  padding-left: 32px;
  border-left: 1px solid #202b49
}

.admin-heading span,
.admin-heading small {
  display: block
}

.admin-heading span {
  font-size: 14px;
  font-weight: 700
}

.admin-heading small {
  color: #8290b5;
  font-size: 10px;
  margin-top: 5px
}

.back-button {
  margin-left: auto;
  border: 1px solid #293657;
  border-radius: 8px;
  background: #111a32;
  color: #a8b5d3;
  padding: 9px 13px;
  font: 11px Inter;
  cursor: pointer
}

.admin-content {
  width: min(1180px, calc(100% - 44px));
  margin: 0 auto;
  padding: 32px 0 55px
}

.admin-grid {
  display: grid;
  grid-template-columns: 1.35fr 1fr;
  gap: 22px
}

.panel {
  border: 1px solid #202b49;
  border-radius: 14px;
  background: #0d1429;
  overflow: hidden
}

.panel-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 22px
}

.panel-title h2 {
  margin: 0;
  font-size: 15px
}

.panel-title p {
  margin: 5px 0 0;
  color: #8290b5;
  font-size: 10px
}

.primary-button {
  border: 0;
  border-radius: 8px;
  background: #1726ad;
  color: #fff;
  font: 600 10px Inter;
  padding: 10px 12px;
  cursor: pointer
}

.user-search {
  margin: 0 20px 10px;
  height: 37px;
  padding: 0 11px;
  display: flex;
  align-items: center;
  gap: 6px;
  border-radius: 8px;
  background: #080e20;
  color: #8290b5
}

.user-search input {
  border: 0;
  outline: 0;
  background: none;
  width: 100%;
  color: #eef2ff;
  font: 10px Inter
}

.user-row {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  text-align: left;
  padding: 11px 20px;
  border: 0;
  border-top: 1px solid #202b49;
  background: none;
  color: #eef2ff;
  cursor: pointer
}

.user-row:hover,
.user-row.active {
  background: #151f3c
}

.user-avatar,
.large-avatar {
  display: grid;
  place-items: center;
  border-radius: 50%;
  color: #fff;
  font-weight: 650;
  flex: none
}

.user-avatar {
  width: 34px;
  height: 34px;
  background: #3248bb;
  font-size: 9px
}

.large-avatar {
  width: 64px;
  height: 64px;
  margin: 0 auto;
  background: #3248bb;
  font-size: 18px
}

.large-avatar-image {
  display: block;
  width: 64px;
  height: 64px;
  margin: 0 auto;
  border-radius: 50%;
  object-fit: cover
}

.remove-avatar {
  margin-top: 10px;
  border: 0;
  background: none;
  color: #ff9da8;
  font: 10px Inter;
  cursor: pointer
}

.user-data {
  min-width: 0;
  flex: 1
}

.user-data b,
.user-data small {
  display: block
}

.user-data b {
  font-size: 11px
}

.user-data small {
  font-size: 9px;
  color: #8290b5;
  margin-top: 4px
}

.role {
  padding: 5px 7px;
  border-radius: 5px;
  background: #192751;
  color: #a7b6ff;
  font-size: 8px
}

.row-arrow {
  color: #8290b5;
  font-size: 18px
}

.selected-profile {
  text-align: center;
  padding: 18px 0 25px
}

.selected-profile h3 {
  margin: 12px 0 5px;
  font-size: 14px
}

.selected-profile p {
  margin: 0 0 10px;
  color: #8290b5;
  font-size: 10px
}

.empty-state {
  display: grid;
  place-items: center;
  min-height: 145px;
  padding: 25px;
  color: #8290b5;
  text-align: center;
  font-size: 11px
}

.table-row {
  display: grid;
  grid-template-columns: 1.2fr .6fr 1.4fr auto auto;
  gap: 12px;
  align-items: center;
  min-height: 52px;
  padding: 0 22px;
  border-top: 1px solid #202b49;
  color: #8290b5;
  font-size: 10px
}

.table-row strong {
  color: #cbd3e9
}

.table-edit {
  border: 0;
  background: none;
  color: #8292ff;
  font: 10px Inter;
  cursor: pointer
}

.table-edit:hover {
  color: #fff
}

.table-delete {
  border: 0;
  background: none;
  color: #ff9aa8;
  font: 10px Inter;
  cursor: pointer
}

.table-delete:hover {
  color: #fff
}

.admin-sections {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  width: 100%;
  gap: 10px;
  margin-top: 22px
}

.admin-create-panel {
  margin-top: 22px
}

.admin-create-form {
  display: grid;
  gap: 10px;
  padding: 0 22px 22px
}

.admin-create-form>input,
.admin-create-form>select,
.admin-create-form>textarea {
  height: 40px;
  border: 1px solid #293657;
  border-radius: 8px;
  background: #080e20;
  color: #eef2ff;
  padding: 0 10px;
  font: 11px Inter
}

.admin-create-form>textarea {
  height: 76px;
  padding-top: 10px;
  resize: vertical
}

.admin-create-form>label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  color: #8290b5;
  font-size: 10px
}

.admin-create-form>label input,
.admin-create-form>label textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #293657;
  border-radius: 8px;
  background: #080e20;
  color: #eef2ff;
  padding: 0 10px;
  font: 11px Inter
}

.admin-create-form>label input {
  height: 40px
}

.admin-create-form>label textarea {
  min-height: 76px;
  padding: 10px;
  resize: vertical
}

.admin-create-form>label.chat-avatar-picker {
  padding: 10px;
  border: 1px dashed #45557e;
  border-radius: 8px;
  color: #a7b5d6;
  cursor: pointer
}

.admin-create-form>label.chat-avatar-picker input {
  height: auto;
  padding: 6px 0;
  border: 0;
  background: transparent;
  color: #8290b5
}

.admin-member-list {
  max-height: 220px;
  overflow: auto;
  border: 1px solid #202b49;
  border-radius: 8px
}

.admin-member-list label {
  display: grid;
  grid-template-columns: 20px 1fr 20px 40px;
  align-items: center;
  gap: 7px;
  padding: 9px;
  border-bottom: 1px solid #202b49;
  color: #bdc7df;
  font-size: 10px
}

.admin-member-list small {
  color: #8290b5;
  font-size: 9px
}

.admin-create-form .save-user {
  width: 100%;
  margin: 0
}

.admin-sections button {
  height: 48px;
  border: 1px solid #202b49;
  border-radius: 9px;
  background: #0d1429;
  color: #9aa8c7;
  font: 11px Inter;
  cursor: pointer
}

.admin-sections button:hover {
  border-color: #475ed2;
  color: #b9c4ff
}

@media(max-width:800px) {
  .admin-grid {
    grid-template-columns: 1fr
  }

  .details-panel {
    display: none
  }

  .admin-sections {
    grid-template-columns: 1fr
  }
}

@media(max-width:500px) {
  .admin-header {
    gap: 12px;
    padding: 0 18px
  }

  .admin-heading {
    display: none
  }

  .admin-content {
    width: calc(100% - 28px);
    padding-top: 20px
  }

  .table-row {
    grid-template-columns: 1.3fr .8fr
  }

  .table-row span:last-child {
    display: none
  }
}

.role-editor,
.admin-field {
  display: block;
  margin: 16px 22px;
  color: #8290b5;
  font-size: 10px
}

.role-editor select,
.admin-field input,
.admin-password {
  display: block;
  width: 100%;
  height: 40px;
  margin-top: 7px;
  border: 1px solid #293657;
  border-radius: 8px;
  background: #080e20;
  color: #eef2ff;
  padding: 0 10px;
  font: 11px Inter
}

.admin-field input {
  box-sizing: border-box
}

.access-form {
  padding: 0 22px 24px
}

.access-form label {
  display: block;
  margin: 14px 0;
  color: #8290b5;
  font-size: 10px
}

.access-form input,
.access-form select {
  display: block;
  width: 100%;
  height: 42px;
  margin-top: 7px;
  box-sizing: border-box;
  border: 1px solid #293657;
  border-radius: 8px;
  background: #080e20;
  color: #eef2ff;
  padding: 0 11px;
  font: 11px Inter
}

.admin-password {
  margin: 0 22px;
  width: calc(100% - 44px);
  box-sizing: border-box
}

.access-actions {
  display: grid;
  gap: 8px;
  margin-top: 14px
}

.access-actions .save-user {
  width: 100%;
  margin: 0
}

.save-user.reset-password {
  background: #68425a
}

.save-user {
  width: calc(100% - 44px);
  height: 40px;
  margin: 14px 22px 0;
  border: 0;
  border-radius: 8px;
  background: #1726ad;
  color: #fff;
  font: 600 10px Inter;
  cursor: pointer
}

.access-actions .save-user {
  width: 100%;
  margin: 0
}

.save-user.secondary {
  background: #1b294b
}

.save-error {
  margin: 10px 22px;
  color: #ff8f9f;
  font-size: 10px
}

.admin-section-result {
  margin-top: 22px
}
</style>
