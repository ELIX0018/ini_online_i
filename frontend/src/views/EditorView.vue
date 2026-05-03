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
        <div v-if="store.isFolderSession && localCurrentFileInfo" class="toolbar-group">
          <span class="toolbar-label">当前文件:</span>
          <span class="toolbar-value">{{ localCurrentFileInfo.name }}</span>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-secondary" @click="copyFileId">
          复制ID
        </button>
        <button v-if="!store.isFolderSession || localCurrentFileInfo" class="btn btn-success" @click="downloadFile">
          下载文件
        </button>
        <button v-if="isCurrentFileExcel" class="btn btn-info" @click="exportToCSV">
          导出CSV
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

        <div v-else-if="store.isFolderSession && !localCurrentFileInfo" class="empty-state">
          <div class="empty-state-icon">📂</div>
          <div class="empty-state-text">请从右侧栏选择文件</div>
          <div class="empty-state-hint">双击文件即可开始编辑</div>
        </div>

        <div v-else-if="localCurrentFileType === 'bin'" class="code-editor-wrapper">
          <BinaryEditor
            :content="localFileContent"
            :remote-users="localRemoteUsersForFile"
            :line-locks="localLineLocks"
            :current-user="store.currentUser"
            @cursor-change="handleCursorChange"
            @content-change="handleContentChange"
          />
        </div>

        <div v-else-if="localCurrentFileType === 'excel'" class="excel-editor-wrapper">
          <ExcelEditor
            :content="localFileContent"
            :remote-users="localRemoteUsersForFile"
            :current-user="store.currentUser"
            @cursor-change="handleCursorChange"
            @content-change="handleContentChange"
          />
        </div>

        <div v-else class="code-editor-wrapper">
          <CodeEditor
            :content="localFileContent"
            :file-type="localCurrentFileType"
            :remote-users="localRemoteUsersForFile"
            :line-locks="localLineLocks"
            :line-owners="localLineOwners"
            :user-colors="store.userColors"
            :current-user="store.currentUser"
            @cursor-change="handleCursorChange"
            @content-change="handleContentChange"
          />
        </div>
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
          <div v-if="store.isFolderSession && localCurrentFileInfo" class="file-info-row">
            <span class="file-info-label">当前文件</span>
            <span class="file-info-value">{{ localCurrentFileInfo.name }}</span>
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

        <div v-if="store.isFolderSession" class="folder-browser-section">
          <div class="section-header">
            <h3 class="user-list-title">文件夹导航</h3>
          </div>
          
          <div class="path-breadcrumb-small">
            <span 
              v-for="(segment, index) in localPathSegments" 
              :key="index"
              class="path-segment-small"
              :class="{ clickable: index < localPathSegments.length - 1, active: index === localPathSegments.length - 1 }"
              @click="navigateToSegment(index)"
            >
              <span v-if="index === 0">📁</span>
              <span>{{ segment.name }}</span>
              <span v-if="index < localPathSegments.length - 1" class="path-separator-small">/</span>
            </span>
          </div>

          <div v-if="localDirectoryChildren.length === 0" class="empty-folder">
            <span>此文件夹为空</span>
          </div>
          <div v-else class="file-list-small">
            <div
              v-for="item in localDirectoryChildren"
              :key="item.path"
              class="file-item-small"
              :class="{ selected: localSelectedItemPath === item.path }"
              @click="selectItem(item)"
              @dblclick="openItem(item)"
            >
              <div class="file-icon-small">
                <span v-if="item.type === 'directory'">📁</span>
                <span v-else-if="item.file_type === 'ini'">📋</span>
                <span v-else-if="item.file_type === 'json'">📄</span>
                <span v-else-if="item.file_type === 'bin'">🔢</span>
                <span v-else-if="item.file_type === 'excel'">📊</span>
                <span v-else>📄</span>
              </div>
              <div class="file-details-small">
                <div class="file-name-small">{{ item.name }}</div>
              </div>
              <div v-if="getUsersForPath(item.path).length > 0" class="file-browsing-users-small">
                <div 
                  v-for="user in getUsersForPath(item.path)" 
                  :key="user.id"
                  class="mini-user-dot-small"
                  :style="{ backgroundColor: user.color }"
                  :title="user.name"
                ></div>
                <span class="user-count-small">{{ getUsersForPath(item.path).length }}</span>
              </div>
            </div>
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
import ExcelEditor from '../components/ExcelEditor.vue'
import axios from 'axios'

const route = useRoute()
const router = useRouter()
const store = useEditorStore()

const showJoinModal = ref(false)
const modalUserName = ref('')
const showLeaveConfirmModal = ref(false)

const localCurrentPath = ref('/')
const localDirectoryChildren = ref([])
const localCurrentFileInfo = ref(null)
const localFileContent = ref(null)
const localCurrentFileType = ref(null)
const localSelectedItemPath = ref(null)
const localLineLocks = ref({})
const localLineOwners = ref({})

const localPathSegments = computed(() => {
  const path = localCurrentPath.value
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

const localRemoteUsersForFile = computed(() => {
  if (!store.isFolderSession) {
    return store.remoteUsers
  }
  
  if (!localCurrentPath.value) {
    return []
  }
  
  return store.remoteUsers.filter(u => u.currentPath === localCurrentPath.value)
})

const sessionTypeLabel = computed(() => {
  return store.isFolderSession ? '文件夹' : '文件'
})

const fileTypeLabel = computed(() => {
  const type = store.fileType
  if (type === 'ini') return 'INI 配置文件'
  if (type === 'json') return 'JSON 数据文件'
  if (type === 'bin') return '二进制文件'
  if (type === 'excel') return 'Excel 表格文件'
  return type || '未知'
})

const isCurrentFileExcel = computed(() => {
  if (store.isFolderSession && localCurrentFileInfo.value) {
    return localCurrentFileInfo.value.file_type === 'excel'
  }
  return store.fileType === 'excel'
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
  
  if (store.isFolderSession && localCurrentFileInfo.value) {
    downloadPath = `?path=${encodeURIComponent(localCurrentPath.value)}`
    fileName = localCurrentFileInfo.value.name
  }
  
  link.href = `/api/download/${store.fileId}${downloadPath}`
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

function exportToCSV() {
  if (!store.fileId) return

  const link = document.createElement('a')
  let downloadPath = ''
  let fileName = store.fileName || 'download'
  
  if (store.isFolderSession && localCurrentFileInfo.value) {
    downloadPath = `?path=${encodeURIComponent(localCurrentPath.value)}`
    fileName = localCurrentFileInfo.value.name
  }
  
  if (fileName.toLowerCase().endsWith(('.xlsx', '.xls', '.xlsm'))) {
    fileName = fileName.substring(0, fileName.lastIndexOf('.')) + '.csv'
  } else {
    fileName = fileName + '.csv'
  }
  
  link.href = `/api/export-csv/${store.fileId}${downloadPath}`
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
  if (store.isFolderSession) {
    sendFolderCursorUpdate(lineNumber)
  } else {
    store.sendCursorUpdate(lineNumber)
  }
}

async function handleContentChange(newContent, lineNumber = null) {
  if (store.isFolderSession) {
    await sendFolderContentUpdate(newContent, lineNumber)
  } else {
    try {
      await store.sendContentUpdate(newContent, lineNumber)
    } catch (e) {
      console.error('Content update failed:', e)
    }
  }
}

async function sendFolderCursorUpdate(lineNumber) {
  if (!store.fileId || !store.currentUser || !localCurrentFileInfo.value) {
    return
  }

  try {
    await axios.post('/api/cursor', {
      file_id: store.fileId,
      user_id: store.currentUser.id,
      line_number: lineNumber,
      path: localCurrentPath.value
    })
  } catch (e) {
    console.error('Cursor update failed:', e)
  }
}

async function sendFolderContentUpdate(newContent, lineNumber = null) {
  if (!store.fileId || !store.currentUser || !localCurrentFileInfo.value) {
    return
  }

  try {
    const response = await axios.post('/api/content', {
      file_id: store.fileId,
      user_id: store.currentUser.id,
      content: newContent,
      line_number: lineNumber,
      path: localCurrentPath.value
    })

    if (response.data.line_owners) {
      localLineOwners.value = response.data.line_owners
    }

    localFileContent.value = newContent
  } catch (e) {
    console.error('Content update failed:', e)
    throw e
  }
}

function selectItem(item) {
  localSelectedItemPath.value = item.path
}

async function openItem(item) {
  localSelectedItemPath.value = null
  
  if (item.type === 'directory') {
    await loadDirectory(item.path)
  } else {
    await loadFile(item.path)
  }
}

function navigateToSegment(index) {
  const segment = localPathSegments.value[index]
  loadDirectory(segment.path)
}

function getUsersForPath(path) {
  return store.getUsersForPath(path)
}

async function loadDirectory(path) {
  if (!store.fileId) return
  
  try {
    const response = await store.loadDirectory(path)
    if (response) {
      localCurrentPath.value = path
      localDirectoryChildren.value = response.children || []
      localCurrentFileInfo.value = null
      localFileContent.value = null
      localCurrentFileType.value = null
      localLineLocks.value = {}
      localLineOwners.value = {}
    }
  } catch (e) {
    console.error('Load directory error:', e)
  }
}

async function loadFile(path) {
  if (!store.fileId) return
  
  try {
    const response = await store.loadFile(path)
    if (response) {
      localCurrentPath.value = path
      localCurrentFileInfo.value = {
        name: response.name,
        path: response.path,
        file_type: response.file_type
      }
      localFileContent.value = response.content
      localCurrentFileType.value = response.file_type
      localLineLocks.value = response.line_locks || {}
      localLineOwners.value = response.line_owners || {}
    }
  } catch (e) {
    console.error('Load file error:', e)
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
    
    if (store.isFolderSession) {
      await loadDirectory('/')
    }
  } catch (e) {
    console.error('Join failed:', e)
    router.push('/')
  }
}

watch(() => store.isFolderSession, (isFolder) => {
  if (isFolder && localDirectoryChildren.value.length === 0) {
    loadDirectory('/')
  }
})

watch(() => store.remoteUsers, (remoteUsers) => {
  if (!store.isFolderSession || !localCurrentFileInfo.value) return
  
  for (const user of remoteUsers) {
    if (user.currentPath === localCurrentPath.value) {
      localLineLocks.value[user.cursorLine] = user.id
    }
  }
}, { deep: true })

watch(() => store.lastContentUpdate, (update) => {
  if (!update || !store.isFolderSession || !localCurrentFileInfo.value) return
  
  if (update.path === localCurrentPath.value) {
    localFileContent.value = update.content
  }
}, { deep: true })

watch(() => store.content, (newContent) => {
  if (!store.isFolderSession) {
    localFileContent.value = newContent
  }
}, { immediate: true })

watch(() => store.fileType, (newType) => {
  if (!store.isFolderSession) {
    localCurrentFileType.value = newType
  }
}, { immediate: true })

onMounted(async () => {
  const fileId = route.params.fileId

  if (!fileId) {
    router.push('/')
    return
  }

  if (store.isSessionActive && store.fileId === fileId) {
    if (store.isFolderSession) {
      if (localDirectoryChildren.value.length === 0) {
        await loadDirectory('/')
      }
    } else {
      localFileContent.value = store.content
      localCurrentFileType.value = store.fileType
    }
    return
  }

  if (store.currentUser) {
    try {
      await store.joinSession(fileId, store.currentUser.name)
      store.connectWebSocket()
      
      if (store.isFolderSession) {
        await loadDirectory('/')
      }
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
.folder-browser-section {
  border-top: 1px solid #3c3c3c;
  padding: 12px 16px;
}

.section-header {
  margin-bottom: 8px;
}

.path-breadcrumb-small {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 12px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.path-segment-small {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 2px 4px;
  border-radius: 3px;
  color: #858585;
  transition: background 0.2s;
  font-size: 11px;
}

.path-segment-small.clickable {
  cursor: pointer;
}

.path-segment-small.clickable:hover {
  background: #2a2a2a;
  color: #ccc;
}

.path-segment-small.active {
  color: #4ecdc4;
  font-weight: 600;
}

.path-separator-small {
  color: #555;
}

.empty-folder {
  padding: 16px;
  text-align: center;
  color: #666;
  font-size: 12px;
}

.file-list-small {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 200px;
  overflow-y: auto;
}

.file-item-small {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  background: #1e1e1e;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
  border: 1px solid transparent;
}

.file-item-small:hover {
  background: #2a2a2a;
}

.file-item-small.selected {
  border-color: #4ecdc4;
  background: rgba(78, 205, 196, 0.1);
}

.file-icon-small {
  font-size: 16px;
  width: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.file-details-small {
  flex: 1;
  min-width: 0;
}

.file-name-small {
  font-size: 12px;
  color: #e0e0e0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-browsing-users-small {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 2px 4px;
  background: #2a2a2a;
  border-radius: 3px;
}

.mini-user-dot-small {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.user-count-small {
  font-size: 10px;
  color: #858585;
  margin-left: 1px;
}
</style>
