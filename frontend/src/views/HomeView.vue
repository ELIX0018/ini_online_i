<template>
  <div class="home-page">
    <div class="home-header">
      <h1 class="home-title">在线INI协作编辑器</h1>
      <p class="home-subtitle">支持INI、JSON、BIN文件的实时协作编辑</p>
    </div>

    <div class="home-content">
      <div class="card">
        <h2 class="card-title">上传文件</h2>
        <p class="form-help" style="margin-bottom: 16px;">
          支持上传 .ini、.json、.bin 文件，上传后将生成一个协作ID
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
          <div class="upload-hint">支持 .ini, .json, .bin 文件</div>
        </div>

        <input
          type="file"
          ref="fileInput"
          class="file-input-hidden"
          @change="handleFileSelect"
          accept=".ini,.json,.bin"
        />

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
            文件类型: {{ uploadResult.file_type }} | 文件名: {{ uploadResult.file_name }}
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

const fileInput = ref(null)
const isDragOver = ref(false)
const uploadResult = ref(null)
const userName = ref('')
const joinFileId = ref('')
const joinUserName = ref('')
const isJoining = ref(false)
const error = ref('')
const uploadError = ref('')

function triggerFileInput() {
  fileInput.value.click()
}

function handleDragOver() {
  isDragOver.value = true
}

function handleDragLeave() {
  isDragOver.value = false
}

function handleDrop(event) {
  isDragOver.value = false
  const files = event.dataTransfer.files
  if (files.length > 0) {
    processFile(files[0])
  }
}

function handleFileSelect(event) {
  const files = event.target.files
  if (files.length > 0) {
    processFile(files[0])
  }
}

async function processFile(file) {
  const validExtensions = ['.ini', '.json', '.bin']
  const fileName = file.name.toLowerCase()

  if (!validExtensions.some(ext => fileName.endsWith(ext))) {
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
