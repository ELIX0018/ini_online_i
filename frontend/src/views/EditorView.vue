<template>
  <div class="editor-page">
    <header class="header">
      <h1 class="header-title">在线INI协作编辑器</h1>
      <div style="display: flex; align-items: center; gap: 16px;">
        <div class="toolbar-group">
          <span class="toolbar-label">文件ID:</span>
          <span class="toolbar-value">{{ store.fileId }}</span>
        </div>
        <div class="toolbar-group">
          <span class="toolbar-label">文件:</span>
          <span class="toolbar-value">{{ store.fileName }}</span>
        </div>
        <div class="toolbar-group">
          <span class="toolbar-label">类型:</span>
          <span class="toolbar-value">{{ fileTypeLabel }}</span>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-secondary" @click="copyFileId">
          复制ID
        </button>
        <button class="btn btn-success" @click="downloadFile">
          下载文件
        </button>
        <button class="btn btn-danger" @click="leaveSession">
          离开
        </button>
      </div>
    </header>

    <div class="editor-container">
      <main class="editor-main">
        <div class="editor-toolbar">
          <div class="toolbar-group">
            <span class="status-dot" :class="store.isConnected ? 'connected' : 'disconnected'"></span>
            <span class="toolbar-label">{{ store.isConnected ? '已连接' : '未连接' }}</span>
          </div>
          <div class="toolbar-group">
            <span class="toolbar-label">同步状态:</span>
            <span class="toolbar-value" :style="syncStatusStyle">
              {{ syncStatusText }}
            </span>
          </div>
          <div v-if="store.lastSyncTime" class="toolbar-group">
            <span class="toolbar-label">最后同步:</span>
            <span class="toolbar-label">{{ formatTime(store.lastSyncTime) }}</span>
          </div>
          <div style="margin-left: auto;" class="toolbar-group">
            <span class="toolbar-label">您的颜色:</span>
            <div
              class="user-color"
              :style="{ backgroundColor: store.currentUser?.color }"
            ></div>
            <span class="toolbar-value">{{ store.currentUser?.name }}</span>
          </div>
        </div>

        <div v-if="!store.isSessionActive" class="empty-state">
          <div class="empty-state-icon">📄</div>
          <div class="empty-state-text">会话未加载</div>
          <div class="empty-state-hint">正在连接到服务器...</div>
        </div>

        <div v-else-if="store.fileType === 'bin'" class="code-editor-wrapper">
          <BinaryEditor
            :content="store.content"
            :remote-users="store.remoteUsers"
            :line-locks="store.lineLocks"
            :current-user="store.currentUser"
            @cursor-change="handleCursorChange"
            @content-change="handleContentChange"
          />
        </div>

        <div v-else class="code-editor-wrapper">
          <CodeEditor
            :content="store.content"
            :file-type="store.fileType"
            :remote-users="store.remoteUsers"
            :line-locks="store.lineLocks"
            :line-owners="store.lineOwners"
            :user-colors="store.userColors"
            :current-user="store.currentUser"
            @cursor-change="handleCursorChange"
            @content-change="handleContentChange"
          />
        </div>
      </main>

      <aside class="editor-sidebar">
        <div class="file-info">
          <h3 class="user-list-title">文件信息</h3>
          <div class="file-info-row">
            <span class="file-info-label">文件名</span>
            <span class="file-info-value">{{ store.fileName }}</span>
          </div>
          <div class="file-info-row">
            <span class="file-info-label">类型</span>
            <span class="file-info-value">{{ fileTypeLabel }}</span>
          </div>
          <div class="file-info-row">
            <span class="file-info-label">协作ID</span>
            <span class="file-info-value" style="font-family: monospace;">{{ store.fileId }}</span>
          </div>
        </div>

        <div class="user-list">
          <h3 class="user-list-title">在线用户 ({{ store.allUsers.length }})</h3>
          <div
            v-for="user in store.allUsers"
            :key="user.id"
            class="user-item"
            :class="{ 'user-self': user.isSelf }"
          >
            <div
              class="user-color"
              :style="{ backgroundColor: user.color }"
            ></div>
            <span class="user-name">
              {{ user.name }}
              <span v-if="user.isSelf" style="color: #0078d4; font-size: 11px;">(你)</span>
            </span>
            <span class="user-line">行 {{ user.cursorLine + 1 }}</span>
          </div>
        </div>

        <div class="sync-status" :class="syncStatusClass">
          <div style="display: flex; align-items: center;">
            <span v-if="store.syncStatus === 'syncing'" style="margin-right: 6px;">⏳</span>
            <span v-else-if="store.syncStatus === 'synced'" style="margin-right: 6px;">✓</span>
            <span v-else-if="store.syncStatus === 'error'" style="margin-right: 6px;">✗</span>
            {{ syncStatusText }}
          </div>
          <div v-if="store.lastSyncTime" style="margin-top: 4px; font-size: 11px;">
            上次同步: {{ formatTime(store.lastSyncTime) }}
          </div>
        </div>
      </aside>
    </div>

    <div v-if="showJoinModal" class="modal-overlay" @click="showJoinModal = false">
      <div class="modal" @click.stop>
        <div class="modal-header">
          <h2 class="modal-title">加入协作</h2>
          <button class="modal-close" @click="showJoinModal = false">&times;</button>
        </div>
        <div class="form-group">
          <label class="form-label">您的昵称</label>
          <input
            v-model="modalUserName"
            class="input form-input"
            placeholder="请输入您的昵称"
            @keyup.enter="joinFromModal"
          />
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="showJoinModal = false">取消</button>
          <button
            class="btn btn-primary"
            @click="joinFromModal"
            :disabled="!modalUserName.trim()"
          >
            加入
          </button>
        </div>
      </div>
    </div>

    <div
      v-if="store.notificationMessage"
      class="notification"
      :class="'notification-' + store.notificationMessage.type"
    >
      <div class="notification-content">
        <span class="notification-icon">
          {{ getNotificationIcon(store.notificationMessage.type) }}
        </span>
        <span>{{ store.notificationMessage.message }}</span>
      </div>
      <button class="notification-close" @click="store.clearNotification">&times;</button>
    </div>

    <div v-if="showLeaveConfirmModal" class="modal-overlay" @click="showLeaveConfirmModal = false">
      <div class="modal" @click.stop>
        <div class="modal-header">
          <h2 class="modal-title">确认退出</h2>
          <button class="modal-close" @click="showLeaveConfirmModal = false">&times;</button>
        </div>
        <div class="modal-body">
          <p>您是当前会话的最后一个在线用户。</p>
          <p>退出后，会话将被关闭，所有未保存的更改将无法恢复。</p>
          <p style="margin-top: 16px; font-weight: 600;">确定要退出吗？</p>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="showLeaveConfirmModal = false">取消</button>
          <button class="btn btn-danger" @click="confirmLeaveSession">确认退出</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useEditorStore } from '../store'
import CodeEditor from '../components/CodeEditor.vue'
import BinaryEditor from '../components/BinaryEditor.vue'

const route = useRoute()
const router = useRouter()
const store = useEditorStore()

const showJoinModal = ref(false)
const modalUserName = ref('')
const showLeaveConfirmModal = ref(false)

const fileTypeLabel = computed(() => {
  const type = store.fileType
  if (type === 'ini') return 'INI 配置文件'
  if (type === 'json') return 'JSON 数据文件'
  if (type === 'bin') return '二进制文件'
  return type
})

const syncStatusText = computed(() => {
  const status = store.syncStatus
  if (status === 'syncing') return '正在同步...'
  if (status === 'synced') return '已同步'
  if (status === 'error') return '同步失败'
  return '等待同步'
})

const syncStatusStyle = computed(() => {
  const status = store.syncStatus
  if (status === 'syncing') return { color: '#ffd700' }
  if (status === 'synced') return { color: '#28a745' }
  if (status === 'error') return { color: '#dc3545' }
  return {}
})

const syncStatusClass = computed(() => {
  const status = store.syncStatus
  if (status === 'syncing') return 'syncing'
  if (status === 'synced') return 'synced'
  if (status === 'error') return 'error'
  return ''
})

function formatTime(time) {
  if (!time) return ''
  const d = new Date(time)
  return d.toLocaleTimeString()
}

function getNotificationIcon(type) {
  switch (type) {
    case 'success':
      return '✓'
    case 'error':
      return '✗'
    case 'warning':
      return '⚠'
    case 'info':
    default:
      return 'ℹ'
  }
}

function copyFileId() {
  if (store.fileId) {
    navigator.clipboard.writeText(store.fileId).then(() => {
    }).catch(() => {
      alert('复制成功: ' + store.fileId)
    })
  }
}

function downloadFile() {
  if (!store.fileId) return

  const link = document.createElement('a')
  link.href = `/api/download/${store.fileId}`
  link.download = store.fileName || 'download'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

function leaveSession() {
  if (store.allUsers.length <= 1) {
    showLeaveConfirmModal.value = true
  } else {
    confirmLeaveSession()
  }
}

function confirmLeaveSession() {
  showLeaveConfirmModal.value = false
  store.leaveSession()
  router.push('/')
}

function handleCursorChange(lineNumber) {
  store.sendCursorUpdate(lineNumber)
}

async function handleContentChange(newContent, lineNumber = null) {
  try {
    await store.sendContentUpdate(newContent, lineNumber)
  } catch (e) {
    console.error('Content update failed:', e)
  }
}

async function joinFromModal() {
  if (!modalUserName.value.trim() || !route.params.fileId) {
    return
  }

  try {
    await store.joinSession(route.params.fileId, modalUserName.value.trim())
    store.connectWebSocket()
    showJoinModal.value = false
  } catch (e) {
    console.error('Join failed:', e)
    router.push('/')
  }
}

onMounted(async () => {
  const fileId = route.params.fileId

  if (!fileId) {
    router.push('/')
    return
  }

  if (store.isSessionActive && store.fileId === fileId) {
    return
  }

  if (store.currentUser) {
    try {
      await store.joinSession(fileId, store.currentUser.name)
      store.connectWebSocket()
    } catch (e) {
      showJoinModal.value = true
    }
  } else {
    showJoinModal.value = true
  }
})

onUnmounted(() => {
})
</script>
