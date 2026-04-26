import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export const useEditorStore = defineStore('editor', () => {
  const currentUser = ref(null)
  const sessionState = ref(null)
  const remoteUsers = ref([])
  const lineLocks = ref({})
  const lineOwners = ref({})
  const userColors = ref({})
  const content = ref(null)
  const fileType = ref(null)
  const fileName = ref(null)
  const sessionFileId = ref(null)
  const isConnected = ref(false)
  const syncStatus = ref('idle')
  const lastSyncTime = ref(null)
  const ws = ref(null)
  const syncInterval = ref(null)
  const notificationMessage = ref(null)

  const isSessionActive = computed(() => !!sessionState.value)
  const allUsers = computed(() => {
    const users = [...remoteUsers.value]
    if (currentUser.value) {
      users.push({ ...currentUser.value, isSelf: true })
    }
    return users
  })

  const API_BASE = '/api'

  async function uploadFile(file) {
    const formData = new FormData()
    formData.append('file', file)

    const response = await axios.post(`${API_BASE}/upload`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    })

    return response.data
  }

  async function joinSession(fileIdParam, userName) {
    console.log('joinSession: Called with', { fileIdParam, userName })

    const response = await axios.post(`${API_BASE}/join`, {
      file_id: fileIdParam,
      user_name: userName
    })

    console.log('joinSession: Response received', response.data)

    const data = response.data
    currentUser.value = {
      id: data.user_id,
      name: data.user_name,
      color: data.user_color,
      cursorLine: 0
    }

    updateSessionState(data.session_state)

    console.log('joinSession: Setting sessionFileId.value to', fileIdParam)
    sessionFileId.value = fileIdParam
    console.log('joinSession: sessionFileId.value is now', sessionFileId.value)

    return data
  }

  async function leaveSession() {
    if (sessionFileId.value && currentUser.value) {
      try {
        await axios.post(`${API_BASE}/leave`, null, {
          params: {
            file_id: sessionFileId.value,
            user_id: currentUser.value.id
          }
        })
      } catch (e) {
        console.error('Leave session error:', e)
      }
    }

    if (ws.value) {
      ws.value.close()
      ws.value = null
    }

    if (syncInterval.value) {
      clearInterval(syncInterval.value)
      syncInterval.value = null
    }

    currentUser.value = null
    sessionState.value = null
    remoteUsers.value = []
    lineLocks.value = {}
    content.value = null
    fileType.value = null
    fileName.value = null
    sessionFileId.value = null
    isConnected.value = false
    syncStatus.value = 'idle'
  }

  function updateSessionState(state) {
    sessionState.value = state
    content.value = state.content
    fileType.value = state.file_type
    fileName.value = state.file_name
    lineLocks.value = state.line_locks || {}
    lineOwners.value = state.line_owners || {}
    userColors.value = state.user_colors || {}

    remoteUsers.value = (state.users || [])
      .filter(u => currentUser.value && u.id !== currentUser.value.id)
      .map(u => ({
        id: u.id,
        name: u.name,
        color: u.color,
        cursorLine: u.cursor_line
      }))
  }

  function connectWebSocket() {
    console.log('connectWebSocket: Called', {
      sessionFileId: sessionFileId.value,
      currentUser: currentUser.value
    })

    if (!sessionFileId.value || !currentUser.value) {
      console.error('WebSocket: sessionFileId or currentUser is null', {
        sessionFileId: sessionFileId.value,
        currentUser: currentUser.value
      })
      return
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws/${sessionFileId.value}/${currentUser.value.id}`

    console.log('WebSocket: Connecting to', wsUrl)

    ws.value = new WebSocket(wsUrl)

    ws.value.onopen = () => {
      console.log('WebSocket: Connection opened')
      isConnected.value = true
      syncStatus.value = 'synced'
      startSyncLoop()
    }

    ws.value.onclose = (event) => {
      console.log('WebSocket: Connection closed', {
        code: event.code,
        reason: event.reason
      })
      isConnected.value = false
      syncStatus.value = 'error'
    }

    ws.value.onerror = (error) => {
      console.error('WebSocket: Error', error)
      isConnected.value = false
      syncStatus.value = 'error'
    }

    ws.value.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data)
        console.log('WebSocket: Received message', message.type)
        handleWebSocketMessage(message)
      } catch (e) {
        console.error('WebSocket: Failed to parse message', e)
      }
    }
  }

  function handleWebSocketMessage(message) {
    switch (message.type) {
      case 'pong':
        break
      case 'sync_response':
        if (message.data) {
          updateSessionState(message.data)
          lastSyncTime.value = new Date()
        }
        break
      case 'cursor_update':
        handleRemoteCursorUpdate(message)
        break
      case 'content_update':
        handleRemoteContentUpdate(message)
        break
      case 'user_join':
        handleUserJoin(message)
        break
      case 'user_leave':
        handleUserLeave(message)
        break
      case 'last_user_leave':
        handleLastUserLeave(message)
        break
    }
  }

  function handleRemoteCursorUpdate(message) {
    const userId = message.user_id
    const data = message.data

    const userIndex = remoteUsers.value.findIndex(u => u.id === userId)
    if (userIndex >= 0) {
      remoteUsers.value[userIndex].cursorLine = data.line_number
    }

    if (lineLocks.value) {
      lineLocks.value[data.line_number] = userId
    }
  }

  function handleRemoteContentUpdate(message) {
    content.value = message.data.content
    lastSyncTime.value = new Date()
    syncStatus.value = 'synced'
  }

  function handleUserJoin(message) {
    const data = message.data
    const userId = message.user_id

    if (currentUser.value && userId === currentUser.value.id) {
      return
    }

    const existingIndex = remoteUsers.value.findIndex(u => u.id === userId)
    if (existingIndex >= 0) {
      return
    }

    remoteUsers.value.push({
      id: userId,
      name: data.user_name,
      color: data.user_color,
      cursorLine: data.cursor_line || 0
    })
  }

  function handleUserLeave(message) {
    const userId = message.user_id

    remoteUsers.value = remoteUsers.value.filter(u => u.id !== userId)

    if (lineLocks.value) {
      for (const line in lineLocks.value) {
        if (lineLocks.value[line] === userId) {
          delete lineLocks.value[line]
        }
      }
    }
  }

  function handleLastUserLeave(message) {
    notificationMessage.value = {
      type: 'warning',
      message: message.data?.message || '当前会话已无用户在线，会话即将关闭',
      userName: message.data?.user_name
    }
  }

  function sendCursorUpdate(lineNumber) {
    if (!ws.value || ws.value.readyState !== WebSocket.OPEN) {
      return
    }

    if (currentUser.value) {
      currentUser.value.cursorLine = lineNumber
    }

    const message = {
      type: 'cursor_update',
      line_number: lineNumber
    }

    ws.value.send(JSON.stringify(message))
  }

  async function sendContentUpdate(newContent, lineNumber = null) {
    if (!sessionFileId.value || !currentUser.value) {
      return
    }

    syncStatus.value = 'syncing'

    try {
      const response = await axios.post(`${API_BASE}/content`, {
        file_id: sessionFileId.value,
        user_id: currentUser.value.id,
        content: newContent,
        line_number: lineNumber
      })

      if (response.data.line_owners) {
        lineOwners.value = response.data.line_owners
      }

      content.value = newContent
      syncStatus.value = 'synced'
      lastSyncTime.value = new Date()
    } catch (e) {
      syncStatus.value = 'error'
      throw e
    }
  }

  function startSyncLoop() {
    if (syncInterval.value) {
      clearInterval(syncInterval.value)
    }

    syncInterval.value = setInterval(() => {
      if (ws.value && ws.value.readyState === WebSocket.OPEN) {
        const message = {
          type: 'sync_request'
        }
        ws.value.send(JSON.stringify(message))
      }
    }, 5000)
  }

  function isLineLocked(lineNumber) {
    if (!lineLocks.value) return false
    if (!currentUser.value) return false

    const lockedBy = lineLocks.value[lineNumber]
    return lockedBy && lockedBy !== currentUser.value.id
  }

  function getLineOwner(lineNumber) {
    if (!lineLocks.value) return null
    const userId = lineLocks.value[lineNumber]
    if (!userId) return null

    return remoteUsers.value.find(u => u.id === userId)
  }

  function clearNotification() {
    notificationMessage.value = null
  }

  return {
    currentUser,
    sessionState,
    remoteUsers,
    lineLocks,
    lineOwners,
    userColors,
    content,
    fileType,
    fileName,
    fileId: sessionFileId,
    isConnected,
    syncStatus,
    lastSyncTime,
    notificationMessage,
    isSessionActive,
    allUsers,
    uploadFile,
    joinSession,
    leaveSession,
    connectWebSocket,
    sendCursorUpdate,
    sendContentUpdate,
    isLineLocked,
    getLineOwner,
    clearNotification
  }
})
