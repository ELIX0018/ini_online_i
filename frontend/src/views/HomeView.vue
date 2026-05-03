<template>
  <div class="home-page">
    <div class="home-header">
      <h1 class="home-title">在线INI协作编辑器</h1>
      <p class="home-subtitle">支持INI、JSON、BIN文件的实时协作编辑</p>
    </div>

    <div class="home-content">
      <div class="card">
        <div class="upload-tabs">
          <button
            class="tab-btn"
            :class="{ active: uploadMode === 'file' }"
            @click="uploadMode = 'file'"
          >
            上传文件
          </button>
          <button
            class="tab-btn"
            :class="{ active: uploadMode === 'folder' }"
            @click="uploadMode = 'folder'"
          >
            上传文件夹
          </button>
        </div>

        <template v-if="uploadMode === 'file'">
          <p class="form-help" style="margin-bottom: 16px;">
            支持上传 .ini、.json、.bin、.xlsx、.xls、.xlsm 文件，上传后将生成一个协作ID
          </p>

          <div
            class="upload-area"
            @click="triggerFileInput"
            @dragover.prevent="handleDragOver"
            @dragleave="handleDragLeave"
            @drop.prevent="handleDrop"
            :class="{ dragover: isDragOver }"
          >
            <div class="upload-icon">📁</div>
            <div class="upload-text">点击或拖拽文件到此处</div>
            <div class="upload-hint">支持 .ini, .json, .bin, .xlsx, .xls, .xlsm 文件</div>
          </div>

          <input
            type="file"
            ref="fileInput"
            class="file-input-hidden"
            @change="handleFileSelect"
            accept=".ini,.json,.bin,.xlsx,.xls,.xlsm"
          />
        </template>

        <template v-else>
          <p class="form-help" style="margin-bottom: 16px;">
            上传包含 .ini、.json、.bin、.xlsx、.xls、.xlsm 文件的文件夹，支持子目录懒加载
          </p>

          <div
            class="upload-area"
            @click="triggerFolderInput"
            @dragover.prevent="handleFolderDragOver"
            @dragleave="handleFolderDragLeave"
            @drop.prevent="handleFolderDrop"
            :class="{ dragover: isFolderDragOver }"
          >
            <div class="upload-icon">📂</div>
            <div class="upload-text">点击或拖拽文件夹到此处</div>
            <div class="upload-hint">支持包含 .ini, .json, .bin, .xlsx, .xls, .xlsm 文件的文件夹</div>
          </div>

          <input
            type="file"
            ref="folderInput"
            class="file-input-hidden"
            @change="handleFolderSelect"
            webkitdirectory
            directory
          />

          <div v-if="pendingFiles.length > 0" class="form-group" style="margin-top: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
              <span class="form-label">已选择 {{ pendingFiles.length }} 个文件</span>
              <button class="btn btn-secondary btn-sm" @click="clearPendingFiles">
                清除
              </button>
            </div>
            <div class="file-list">
              <div v-for="file in pendingFiles.slice(0, 10)" :key="file.webkitRelativePath || file.name" class="file-item">
                <span>{{ file.webkitRelativePath || file.name }}</span>
              </div>
              <div v-if="pendingFiles.length > 10" class="file-item">
                <span>... 还有 {{ pendingFiles.length - 10 }} 个文件</span>
              </div>
            </div>
          </div>
        </template>

        <div v-if="uploadResult" class="form-group" style="margin-top: 20px;">
          <label class="form-label">您的协作ID（请分享给其他用户）</label>
          <div class="input" style="display: flex; align-items: center; justify-content: space-between;">
            <span style="font-family: monospace; font-size: 18px; font-weight: bold; color: #4ecdc4;">
              {{ uploadResult.file_id }}
            </span>
            <button class="btn btn-primary" @click="copyFileId">
              复制
            </button>
          </div>
          <div class="form-help">
            类型: {{ uploadResult.session_type === 'folder' ? '文件夹' : '文件' }} | 
            名称: {{ uploadResult.file_name }}
            <span v-if="uploadResult.file_type"> | 格式: {{ uploadResult.file_type }}</span>
          </div>
        </div>

        <div v-if="uploadResult" class="form-group" style="margin-top: 16px;">
          <label class="form-label">输入您的昵称开始编辑</label>
          <input
            v-model="userName"
            class="input form-input"
            placeholder="请输入您的昵称"
            @keyup.enter="startEditing"
          />
          <button
            class="btn btn-success"
            style="width: 100%; margin-top: 12px;"
            @click="startEditing"
            :disabled="!userName.trim() || isJoining"
          >
            <span v-if="isJoining">加入中...</span>
            <span v-else>开始编辑</span>
          </button>
        </div>

        <div v-if="uploadError" class="form-group" style="margin-top: 16px;">
          <div style="color: #dc3545; font-size: 14px; padding: 10px; background-color: rgba(220, 53, 69, 0.1); border-radius: 4px;">
            {{ uploadError }}
          </div>
        </div>
      </div>

      <div class="card">
        <h2 class="card-title">加入协作</h2>
        <p class="form-help" style="margin-bottom: 16px;">
          输入其他用户分享的协作ID，加入实时协作编辑
        </p>

        <div class="form-group">
          <label class="form-label">协作ID</label>
          <input
            v-model="joinFileId"
            class="input form-input"
            placeholder="请输入协作ID (如: A1B2C3D4)"
            style="text-transform: uppercase;"
          />
        </div>

        <div class="form-group">
          <label class="form-label">您的昵称</label>
          <input
            v-model="joinUserName"
            class="input form-input"
            placeholder="请输入您的昵称"
          />
        </div>

        <button
          class="btn btn-primary"
          style="width: 100%;"
          @click="joinSession"
          :disabled="!joinFileId.trim() || !joinUserName.trim() || isJoining"
        >
          <span v-if="isJoining">加入中...</span>
          <span v-else>加入协作</span>
        </button>

        <div v-if="error" class="form-group" style="margin-top: 16px;">
          <div style="color: #dc3545; font-size: 14px; padding: 10px; background-color: rgba(220, 53, 69, 0.1); border-radius: 4px;">
            {{ error }}
          </div>
        </div>

        <div class="form-group" style="margin-top: 24px;">
          <h3 style="font-size: 14px; color: #cccccc; margin-bottom: 12px;">功能说明</h3>
          <ul style="font-size: 13px; color: #858585; padding-left: 20px;">
            <li style="margin-bottom: 8px;">支持解析 INI、JSON、BIN 三种文件格式</li>
            <li style="margin-bottom: 8px;">BIN 文件以两列显示：十六进制和 ASCII</li>
            <li style="margin-bottom: 8px;">支持文件夹上传，子目录懒加载</li>
            <li style="margin-bottom: 8px;">实时协作编辑，每5秒自动同步</li>
            <li style="margin-bottom: 8px;">看到其他用户的光标位置（不同颜色）</li>
            <li style="margin-bottom: 8px;">行锁定机制，防止编辑冲突</li>
            <li>支持文件离线下载</li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useEditorStore } from '../store'

const router = useRouter()
const store = useEditorStore()

const uploadMode = ref('file')
const fileInput = ref(null)
const folderInput = ref(null)
const isDragOver = ref(false)
const isFolderDragOver = ref(false)
const uploadResult = ref(null)
const userName = ref('')
const joinFileId = ref('')
const joinUserName = ref('')
const isJoining = ref(false)
const error = ref('')
const uploadError = ref('')
const pendingFiles = ref([])

function triggerFileInput() {
  fileInput.value.click()
}

function triggerFolderInput() {
  folderInput.value.click()
}

function handleDragOver() {
  isDragOver.value = true
}

function handleDragLeave() {
  isDragOver.value = false
}

function handleFolderDragOver() {
  isFolderDragOver.value = true
}

function handleFolderDragLeave() {
  isFolderDragOver.value = false
}

function handleDrop(event) {
  isDragOver.value = false
  const files = event.dataTransfer.files
  if (files.length > 0) {
    processFile(files[0])
  }
}

function handleFolderDrop(event) {
  isFolderDragOver.value = false
  const items = event.dataTransfer.items
  
  if (items && items.length > 0) {
    const entries = []
    for (let i = 0; i < items.length; i++) {
      const entry = items[i].webkitGetAsEntry?.()
      if (entry) {
        entries.push(entry)
      }
    }
    
    if (entries.length > 0) {
      collectFilesFromEntries(entries).then(files => {
        if (files.length > 0) {
          pendingFiles.value = files
          uploadFolder(files)
        }
      })
      return
    }
  }
  
  const files = event.dataTransfer.files
  if (files.length > 0) {
    pendingFiles.value = Array.from(files)
    uploadFolder(Array.from(files))
  }
}

async function collectFilesFromEntries(entries) {
  const files = []
  
  async function traverse(entry, path = '') {
    return new Promise((resolve) => {
      if (entry.isFile) {
        entry.file(file => {
          file.webkitRelativePath = path + file.name
          files.push(file)
          resolve()
        })
      } else if (entry.isDirectory) {
        const dirReader = entry.createReader()
        dirReader.readEntries(async (entries) => {
          for (const e of entries) {
            await traverse(e, path + entry.name + '/')
          }
          resolve()
        })
      } else {
        resolve()
      }
    })
  }
  
  for (const entry of entries) {
    await traverse(entry)
  }
  
  return files
}

function handleFileSelect(event) {
  const files = event.target.files
  if (files.length > 0) {
    processFile(files[0])
  }
}

function handleFolderSelect(event) {
  const files = event.target.files
  if (files.length > 0) {
    pendingFiles.value = Array.from(files)
    uploadFolder(Array.from(files))
  }
}

function clearPendingFiles() {
  pendingFiles.value = []
  if (folderInput.value) {
    folderInput.value.value = ''
  }
}

const validExtensions = ['.ini', '.json', '.bin', '.xlsx', '.xls', '.xlsm']

function isValidFile(file) {
  const fileName = file.name.toLowerCase()
  return validExtensions.some(ext => fileName.endsWith(ext))
}

async function processFile(file) {
  if (!isValidFile(file)) {
    uploadError.value = '不支持的文件格式，请上传 .ini、.json 或 .bin 文件'
    return
  }

  uploadError.value = ''

  try {
    const result = await store.uploadFile(file)
    uploadResult.value = result
    uploadError.value = ''
  } catch (e) {
    console.error('Upload error:', e)
    uploadError.value = e.response?.data?.detail || '上传文件失败'
  }
}

async function uploadFolder(files) {
  const validFiles = files.filter(isValidFile)
  
  if (validFiles.length === 0) {
    uploadError.value = '文件夹中没有找到支持的文件格式（.ini、.json、.bin）'
    return
  }

  uploadError.value = ''

  try {
    const folderName = getFolderName(files)
    const result = await store.uploadFolder(validFiles, folderName)
    uploadResult.value = result
    uploadError.value = ''
  } catch (e) {
    console.error('Upload error:', e)
    uploadError.value = e.response?.data?.detail || '上传文件夹失败'
  }
}

function getFolderName(files) {
  if (files.length === 0) return 'uploaded_folder'
  
  const firstFile = files[0]
  const relativePath = firstFile.webkitRelativePath || firstFile.name
  const parts = relativePath.replace(/\\/g, '/').split('/')
  
  if (parts.length > 1) {
    return parts[0]
  }
  
  return 'uploaded_folder'
}

function copyFileId() {
  if (uploadResult.value) {
    navigator.clipboard.writeText(uploadResult.value.file_id).then(() => {
    }).catch(() => {
      alert('复制成功: ' + uploadResult.value.file_id)
    })
  }
}

async function startEditing() {
  if (!uploadResult.value || !userName.value.trim()) {
    return
  }

  isJoining.value = true
  uploadError.value = ''

  try {
    console.log('startEditing: Joining session with file_id:', uploadResult.value.file_id)
    await store.joinSession(uploadResult.value.file_id, userName.value.trim())
    console.log('startEditing: Session joined, connecting WebSocket')
    store.connectWebSocket()
    console.log('startEditing: Navigating to editor')
    router.push(`/editor/${uploadResult.value.file_id}`)
  } catch (e) {
    console.error('startEditing error:', e)
    uploadError.value = e.response?.data?.detail || '加入会话失败'
  } finally {
    isJoining.value = false
  }
}

async function joinSession() {
  if (!joinFileId.value.trim() || !joinUserName.value.trim()) {
    return
  }

  isJoining.value = true
  error.value = ''

  try {
    await store.joinSession(joinFileId.value.trim().toUpperCase(), joinUserName.value.trim())
    store.connectWebSocket()
    router.push(`/editor/${joinFileId.value.trim().toUpperCase()}`)
  } catch (e) {
    error.value = e.response?.data?.detail || '加入会话失败，请检查协作ID是否正确'
  } finally {
    isJoining.value = false
  }
}

onUnmounted(() => {
})
</script>

<style scoped>
.upload-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.tab-btn {
  padding: 8px 16px;
  border: 1px solid #444;
  background: #2a2a2a;
  color: #aaa;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s;
}

.tab-btn:hover {
  background: #333;
  color: #ccc;
}

.tab-btn.active {
  background: #4ecdc4;
  color: white;
  border-color: #4ecdc4;
}

.file-list {
  max-height: 150px;
  overflow-y: auto;
  background: #1e1e1e;
  border-radius: 4px;
  padding: 8px;
}

.file-item {
  padding: 4px 8px;
  font-size: 12px;
  color: #858585;
  font-family: monospace;
}

.file-item:hover {
  background: #2a2a2a;
}

.btn-sm {
  padding: 4px 8px;
  font-size: 12px;
}
</style>
