<template>
  <div class="binary-editor" ref="editorRef">
    <div class="binary-column binary-column-offset">
      <div
        v-for="(line, index) in displayLines"
        :key="index"
        class="binary-line"
        :class="{
          active: currentLine === index,
          locked: isLineLocked(index)
        }"
        @click="selectLine(index)"
      >
        <span class="binary-offset">{{ line.offset }}</span>
      </div>
    </div>

    <div class="binary-column binary-column-hex">
      <div
        v-for="(line, index) in displayLines"
        :key="index"
        class="binary-line"
        :class="{
          active: currentLine === index,
          locked: isLineLocked(index)
        }"
        @click="selectLine(index)"
        :style="getLineStyle(index)"
      >
        <span class="binary-hex">{{ line.hex_data }}</span>
      </div>
    </div>

    <div class="binary-column binary-column-ascii">
      <div
        v-for="(line, index) in displayLines"
        :key="index"
        class="binary-line"
        :class="{
          active: currentLine === index,
          locked: isLineLocked(index)
        }"
        @click="selectLine(index)"
        :style="getLineStyle(index)"
      >
        <span class="binary-ascii">{{ line.ascii_data }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'

const props = defineProps({
  content: {
    type: Array,
    default: () => []
  },
  remoteUsers: {
    type: Array,
    default: () => []
  },
  lineLocks: {
    type: Object,
    default: () => ({})
  },
  currentUser: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['cursor-change', 'content-change'])

const editorRef = ref(null)
const currentLine = ref(0)

const displayLines = computed(() => {
  if (!props.content || !Array.isArray(props.content)) {
    return []
  }
  return props.content
})

function isLineLocked(lineNumber) {
  const lockUser = props.lineLocks[lineNumber]
  if (!lockUser) return false
  if (!props.currentUser) return true
  return lockUser !== props.currentUser.id
}

function getLineOwner(lineNumber) {
  const lockUserId = props.lineLocks[lineNumber]
  if (!lockUserId) return null

  return props.remoteUsers.find(u => u.id === lockUserId)
}

function getLineStyle(lineNumber) {
  const style = {}

  if (lineNumber === currentLine.value && props.currentUser) {
    style.backgroundColor = props.currentUser.color + '20'
  }

  const remoteUser = props.remoteUsers.find(u => u.cursorLine === lineNumber)
  if (remoteUser && lineNumber !== currentLine.value) {
    style.backgroundColor = remoteUser.color + '20'
  }

  return style
}

function selectLine(lineNumber) {
  if (isLineLocked(lineNumber)) {
    const owner = getLineOwner(lineNumber)
    if (owner) {
      console.log(`Line ${lineNumber} is locked by ${owner.name}`)
    }
    return
  }

  currentLine.value = lineNumber
  emit('cursor-change', lineNumber)
}

function handleKeyDown(event) {
  let newLine = currentLine.value

  switch (event.key) {
    case 'ArrowUp':
      if (currentLine.value > 0) {
        newLine = currentLine.value - 1
      }
      event.preventDefault()
      break
    case 'ArrowDown':
      if (currentLine.value < displayLines.value.length - 1) {
        newLine = currentLine.value + 1
      }
      event.preventDefault()
      break
    case 'PageUp':
      newLine = Math.max(0, currentLine.value - 20)
      event.preventDefault()
      break
    case 'PageDown':
      newLine = Math.min(displayLines.value.length - 1, currentLine.value + 20)
      event.preventDefault()
      break
    default:
      return
  }

  if (!isLineLocked(newLine)) {
    selectLine(newLine)
  }
}

watch(() => props.remoteUsers, (newUsers) => {
  for (const user of newUsers) {
    if (user.cursorLine >= 0) {
    }
  }
}, { deep: true })

onMounted(() => {
  if (editorRef.value) {
    editorRef.value.addEventListener('keydown', handleKeyDown)
    editorRef.value.setAttribute('tabindex', '0')
  }
})
</script>

<style scoped>
.binary-editor {
  display: flex;
  height: 100%;
  overflow: hidden;
  background-color: #1e1e1e;
}

.binary-column {
  height: 100%;
  overflow-y: auto;
  overflow-x: auto;
}

.binary-column::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.binary-column::-webkit-scrollbar-track {
  background: #1e1e1e;
}

.binary-column::-webkit-scrollbar-thumb {
  background: #3c3c3c;
  border-radius: 4px;
}

.binary-column::-webkit-scrollbar-thumb:hover {
  background: #454545;
}

.binary-column-offset {
  width: 100px;
  background-color: #252526;
  border-right: 1px solid #3c3c3c;
  flex-shrink: 0;
}

.binary-column-hex {
  flex: 2;
  background-color: #1e1e1e;
  border-right: 1px solid #3c3c3c;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 14px;
  min-width: 300px;
}

.binary-column-ascii {
  flex: 1;
  background-color: #1e1e1e;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 14px;
  min-width: 150px;
}

.binary-line {
  display: flex;
  align-items: center;
  padding: 0 12px;
  white-space: nowrap;
  cursor: pointer;
  line-height: 1.6;
  min-height: 22px;
}

.binary-line:hover {
  background-color: #2a2d2e;
}

.binary-line.active {
  background-color: rgba(0, 120, 212, 0.3);
}

.binary-line.locked {
  opacity: 0.5;
  cursor: not-allowed;
}

.binary-offset {
  color: #858585;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
}

.binary-hex {
  color: #569cd6;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  letter-spacing: 2px;
}

.binary-ascii {
  color: #ce9178;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  letter-spacing: 3px;
}

.binary-column-offset .binary-line {
  justify-content: flex-end;
  padding-right: 16px;
}
</style>
