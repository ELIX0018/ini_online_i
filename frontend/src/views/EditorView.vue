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
          <span class="toolbar-label">类型:</span>
          <span class="toolbar-value">{{ sessionTypeLabel }}</span>
        </div>
        <div v-if="!store.isFolderSession" class="toolbar-group">
          <span class="toolbar-label">文件:</span>
          <span class="toolbar-value">{{ store.fileName }}</span>
        </div>
        <div v-if="store.isFolderSession && store.currentFileInfo" class="toolbar-group">
          <span class="toolbar-label">当前文件:</span>
          <span class="toolbar-value">{{ store.currentFileInfo.name }}</span>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-secondary" @click="copyFileId">
          复制ID
        </button>
        <button v-if="!store.isFolderSession || store.currentFileInfo" class="btn btn-success" @click="downloadFile">
          下载文件
        </button>
        <button class="btn btn-danger" @click="leaveSession">
          离开
        </button>
      </div>
    </header>

    <div v-if="store.isFolderSession" class="path-navigation">
      <div class="path-breadcrumb">
        <span 
          v-for="(segment, index) in pathSegments" 
          :key="index"
          class="path-segment"
          :class="{ clickable: index < pathSegments.length - 1, active: index === pathSegments.length - 1 }"
          @dblclick="navigateToSegment(index)"
        >
          <span v-if="index === 0" class="path-icon">📁</span>
          <span>{{ segment.name }}</span>
          <span v-if="index < pathSegments.length - 1" class="path-separator">/</span>
        </span>
      </div>
      <div v-if="store.browsingUsers.length > 0" class="browsing-users">
        <span class="browsing-label">正在浏览:</span>
        <div class="browsing-user-list">
          <span 
            v-for="user in store.browsingUsers" 
            :key="user.id"
            class="browsing-user"
          >
            <span class="user-color-dot" :style="{ backgroundColor: user.color }"></span>
            <span>{{ user.name }}</span>
          </span>
        </div>
      </div>
    </div>

    <div class="editor-container" :class="{ 'with-path-nav': store.isFolderSession }">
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

        <template v-if="store.isFolderSession">
          <div v-if="!store.currentFileInfo" class="folder-browser">
            <div v-if="store.directoryChildren.length === 0" class="empty-state">
              <div class="empty-state-icon">📂</div>
              <div class="empty-state-text">此文件夹为空</div>
              <div class="empty-state-hint">没有找到支持的文件格式</div>
            </div>
            <div v-else class="file-list">
              <div
                v-for="item in store.directoryChildren"
                :key="item.path"
                class="file-item"
                :class="{ selected: selectedItemPath === item.path }"
                @click="selectItem(item)"
                @dblclick="openItem(item)"
              >
                <div class="file-icon">
                  <span v-if="item.type === 'directory'">📁</span>
                  <span v-else-if="item.file_type === 'ini'">📋</span>
                  <span v-else-if="item.file_type === 'json'">📄</span>
                  <span v-else-if="item.file_type === 'bin'">🔢</span>
                  <span v-else>📄</span>
                </div>
                <div class="file-details">
                  <div class="file-name">{{ item.name }}</div>
                  <div class="file-type-label">
                    {{ item.type === 'directory' ? '文件夹' : (item.file_type ? item.file_type.toUpperCase() : '文件') }}
                  </div>
                </div>
                <div v-if="getUsersForPath(item.path).length > 0" class="file-browsing-users">
                  <div 
                    v-for="user in getUsersForPath(item.path)" 
                    :key="user.id"
                    class="mini-user-dot"
                    :style="{ backgroundColor: user.color }"
                    :title="user.name"
                  ></div>
                  <span class="user-count">{{ getUsersForPath(item.path).length }}</span>
                </div>
              </div>
            </div>
          </div>

          <div v-else class="code-editor-wrapper">
            <BinaryEditor
              v-if="store.fileType === 'bin'"
              :content="store.content"
              :remote-users="store.remoteUsers"
              :line-locks="store.lineLocks"
              :current-user="store.currentUser"
              @cursor-change="handleCursorChange"
              @content-change="handleContentChange"
            />
            <CodeEditor
              v-else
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
        </template>

        <template v-else>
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
        </template>
      </main>

      <aside class="editor-sidebar">
        <div class="file-info">
          <h3 class="user-list-title">会话信息</h3>
          <div class="file-info-row">
            <span class="file-info-label">会话类型</span>
            <span class="file-info-value">{{ sessionTypeLabel }}</span>
          </div>
          <div class="file-info-row">
            <span class="file-info-label">名称</span>
            <span class="file-info-value">{{ store.fileName }}</span>
          </div>
          <div v-if="!store.isFolderSession" class="file-info-row">
            <span class="file-info-label">文件类型</span>
            <span class="file-info-value">{{ fileTypeLabel }}</span>
          </div>
          <div v-if="store.isFolderSession && store.currentFileInfo" class="file-info-row">
            <span class="file-info-label">当前文件</span>
            <span class="file-info-value">{{ store.currentFileInfo.name }}</span>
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
            <span v-if="user.currentPath" class="user-path" :title="user.currentPath">
              {{ truncatePath(user.currentPath) }}
            </span>
            <span v-else class="user-line">行 {{ user.cursorLine + 1 }}</span>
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
const selectedItemPath = ref(null)

const pathSegments = computed(() => {
  const path = store.currentPath
  if (!path || path === '/') {
    return [{ name: '根目录', path: '/' }]
  }
  
  const parts = path.replace(/^\/|\/$/g, '').split('/')
  const segments = [{ name: '根目录', path: '/' }]
  
  let currentPath = ''
  for (const part of parts) {
    currentPath += '/' + part
    segments.push({ name: part, path: currentPath })
  }
  
  return segments
})

const sessionTypeLabel = computed(() => {
  return store.isFolderSession ? '文件夹' : '文件'
})

const fileTypeLabel = computed(() => {
  const type = store.fileType
  if (type === 'ini') return 'INI 配置文件'
  if (type === 'json') return 'JSON 数据文件'
  if (type === 'bin') return '二进制文件'
  return type || '未知'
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

function truncatePath(path) {
  if (!path) return ''
  if (path.length > 20) {
    return '...' + path.slice(-17)
  }
  return path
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
  let downloadPath = ''
  let fileName = store.fileName || 'download'
  
  if (store.isFolderSession && store.currentFileInfo) {
    downloadPath = `?path=${encodeURIComponent(store.currentPath)}`
    fileName = store.currentFileInfo.name
  }
  
  link.href = `/api/download/${store.fileId}${downloadPath}`
  link.download = fileName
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

function selectItem(item) {
  selectedItemPath.value = item.path
}

async function openItem(item) {
  await store.navigateTo(item.path)
  selectedItemPath.value = null
}

function navigateToSegment(index) {
  if (index >= pathSegments.value.length - 1) return
  
  const segment = pathSegments.value[index]
  store.navigateTo(segment.path)
}

function getUsersForPath(path) {
  return store.getUsersForPath(path)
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

<style scoped>
.path-navigation {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 24px;
  background: #1e1e1e;
  border-bottom: 1px solid #3c3c3c;
}

.path-breadcrumb {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
}

.path-segment {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 4px;
  color: #858585;
  transition: background 0.2s;
}

.path-segment.clickable {
  cursor: pointer;
}

.path-segment.clickable:hover {
  background: #2a2a2a;
  color: #ccc;
}

.path-segment.active {
  color: #4ecdc4;
  font-weight: 600;
}

.path-icon {
  font-size: 16px;
}

.path-separator {
  color: #555;
  margin-left: 4px;
}

.browsing-users {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.browsing-label {
  color: #858585;
}

.browsing-user-list {
  display: flex;
  gap: 8px;
}

.browsing-user {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  background: #2a2a2a;
  border-radius: 4px;
  color: #ccc;
}

.user-color-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.folder-browser {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}

.file-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #1e1e1e;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
  border: 1px solid transparent;
}

.file-item:hover {
  background: #2a2a2a;
}

.file-item.selected {
  border-color: #4ecdc4;
  background: rgba(78, 205, 196, 0.1);
}

.file-icon {
  font-size: 24px;
  width: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.file-details {
  flex: 1;
}

.file-name {
  font-size: 14px;
  color: #e0e0e0;
  font-weight: 500;
}

.file-type-label {
  font-size: 12px;
  color: #858585;
}

.file-browsing-users {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  background: #2a2a2a;
  border-radius: 4px;
}

.mini-user-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.user-count {
  font-size: 11px;
  color: #858585;
  margin-left: 2px;
}

.user-path {
  font-size: 10px;
  color: #666;
  font-family: monospace;
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
