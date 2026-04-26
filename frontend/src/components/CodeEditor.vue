<template>
  <div class="code-editor-wrapper">
    <div ref="editorRef" class="codemirror-editor"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { EditorState, Compartment, StateEffect, StateField, RangeSet } from '@codemirror/state'
import { EditorView, keymap, lineNumbers, ViewPlugin, Decoration } from '@codemirror/view'
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands'
import { syntaxHighlighting, defaultHighlightStyle } from '@codemirror/language'
import { json } from '@codemirror/legacy-modes/mode/javascript'
import { StreamLanguage } from '@codemirror/language'
import { oneDark } from '@codemirror/theme-one-dark'

const props = defineProps({
  content: {
    type: [Object, Array, String],
    default: null
  },
  fileType: {
    type: String,
    default: 'ini'
  },
  remoteUsers: {
    type: Array,
    default: () => []
  },
  lineLocks: {
    type: Object,
    default: () => ({})
  },
  lineOwners: {
    type: Object,
    default: () => ({})
  },
  userColors: {
    type: Object,
    default: () => ({})
  },
  currentUser: {
    type: Object,
    default: null
  }
})

const updateLineOwnersEffect = StateEffect.define()

const lineOwnerField = StateField.define({
  create() {
    return { lineOwners: {}, userColors: {} }
  },
  update(value, transaction) {
    for (const effect of transaction.effects) {
      if (effect.is(updateLineOwnersEffect)) {
        return {
          lineOwners: effect.value.lineOwners,
          userColors: effect.value.userColors
        }
      }
    }
    return value
  }
})

function createLineOwnerDecorations(view) {
  const decorations = []
  const { lineOwners, userColors } = view.state.field(lineOwnerField, false) || { lineOwners: {}, userColors: {} }

  for (let i = 1; i <= view.state.doc.lines; i++) {
    const line = view.state.doc.line(i)
    const lineNumber = i - 1
    const ownerId = lineOwners[lineNumber]

    if (ownerId && userColors[ownerId]) {
      const color = userColors[ownerId]
      const deco = Decoration.line({
        attributes: {
          style: `--user-color: ${color}; color: ${color} !important`
        }
      })
      decorations.push(deco.range(line.from, line.from))
    }
  }

  return RangeSet.of(decorations)
}

const lineOwnerPlugin = ViewPlugin.fromClass(
  class {
    constructor(view) {
      this.decorations = createLineOwnerDecorations(view)
    }

    update(update) {
      if (update.docChanged || update.selectionSet || 
          update.transactions.some(t => t.effects.some(e => e.is(updateLineOwnersEffect)))) {
        this.decorations = createLineOwnerDecorations(update.view)
      }
    }
  },
  {
    decorations: v => v.decorations
  }
)

const emit = defineEmits(['cursor-change', 'content-change'])

const editorRef = ref(null)
let view = null
let isUpdating = false
let lastCursorLine = -1

const languageCompartment = new Compartment()
const themeCompartment = new Compartment()

function contentToString(content, fileType) {
  if (content === null || content === undefined) {
    return ''
  }

  if (typeof content === 'string') {
    return content
  }

  if (fileType === 'json') {
    try {
      return JSON.stringify(content, null, 2)
    } catch (e) {
      return String(content)
    }
  }

  if (fileType === 'ini') {
    return iniToString(content)
  }

  return String(content)
}

function iniToString(content) {
  if (!content || typeof content !== 'object') {
    return ''
  }

  let result = ''

  if (content['DEFAULT'] && Object.keys(content['DEFAULT']).length > 0) {
    for (const [key, value] of Object.entries(content['DEFAULT'])) {
      result += `${key} = ${value}\n`
    }
    if (result) result += '\n'
  }

  for (const [section, options] of Object.entries(content)) {
    if (section === 'DEFAULT') continue

    result += `[${section}]\n`
    for (const [key, value] of Object.entries(options)) {
      result += `${key} = ${value}\n`
    }
    result += '\n'
  }

  return result.trim()
}

function parseContent(text, fileType) {
  if (fileType === 'json') {
    try {
      return JSON.parse(text)
    } catch (e) {
      return text
    }
  }

  if (fileType === 'ini') {
    return parseIni(text)
  }

  return text
}

function parseIni(text) {
  const result = {}
  let currentSection = 'DEFAULT'
  result[currentSection] = {}

  const lines = text.split('\n')

  for (const line of lines) {
    const trimmed = line.trim()

    if (!trimmed || trimmed.startsWith(';') || trimmed.startsWith('#')) {
      continue
    }

    const sectionMatch = trimmed.match(/^\[([^\]]+)\]$/)
    if (sectionMatch) {
      currentSection = sectionMatch[1]
      if (!result[currentSection]) {
        result[currentSection] = {}
      }
      continue
    }

    const eqIndex = trimmed.indexOf('=')
    if (eqIndex > 0) {
      const key = trimmed.substring(0, eqIndex).trim()
      const value = trimmed.substring(eqIndex + 1).trim()

      if (key) {
        result[currentSection][key] = value
      }
    }
  }

  if (Object.keys(result['DEFAULT']).length === 0) {
    delete result['DEFAULT']
  }

  return result
}

const customTheme = EditorView.theme({
  '&': {
    height: '100%'
  },
  '.cm-content': {
    padding: '2px 0'
  },
  '.cm-line': {
    position: 'relative',
    paddingLeft: '4px',
    lineHeight: '1.4'
  },
  '.cm-gutters': {
    backgroundColor: '#1e1e1e',
    borderRight: '1px solid #3c3c3c'
  },
  '.cm-gutterElement': {
    padding: '0 8px'
  },
  '.cm-scroller': {
    overflow: 'auto'
  }
}, { dark: true })

function createUserColorTheme() {
  return EditorView.theme({
    '.cm-line': {
      color: 'var(--user-color, inherit)'
    }
  }, { dark: true })
}

function isLineLocked(lineNumber) {
  const lockUser = props.lineLocks[lineNumber]
  if (!lockUser) return false
  if (!props.currentUser) return true
  return lockUser !== props.currentUser.id
}

const cursorListener = EditorView.updateListener.of((update) => {
  const state = update.view.state
  const cursorPos = state.selection.main.head
  const lineNumber = state.doc.lineAt(cursorPos).number - 1

  if (update.selectionSet) {
    if (lineNumber !== lastCursorLine) {
      lastCursorLine = lineNumber
      emit('cursor-change', lineNumber)
    }
  }

  if (update.docChanged && !isUpdating) {
    const newText = state.doc.toString()
    const parsedContent = parseContent(newText, props.fileType)
    emit('content-change', parsedContent, lineNumber)
  }
})

function createEditor() {
  const contentStr = contentToString(props.content, props.fileType)
  const userColorTheme = createUserColorTheme()

  const extensions = [
    lineNumbers(),
    history(),
    keymap.of([...defaultKeymap, ...historyKeymap]),
    themeCompartment.of(oneDark),
    userColorTheme,
    cursorListener,
    EditorView.lineWrapping,
    lineOwnerField,
    lineOwnerPlugin
  ]

  if (props.fileType === 'json') {
    extensions.push(languageCompartment.of(StreamLanguage.define(json)))
    extensions.push(syntaxHighlighting(defaultHighlightStyle, { fallback: true }))
  }

  const state = EditorState.create({
    doc: contentStr,
    extensions
  })

  view = new EditorView({
    state,
    parent: editorRef.value
  })

  if (props.lineOwners && Object.keys(props.lineOwners).length > 0) {
    updateLineOwnersInEditor()
  }
}

function updateLineOwnersInEditor() {
  if (!view) return

  const effect = updateLineOwnersEffect.of({
    lineOwners: props.lineOwners || {},
    userColors: props.userColors || {}
  })

  view.dispatch({
    effects: effect
  })
}

function updateEditorContent() {
  if (!view) return

  const newContentStr = contentToString(props.content, props.fileType)
  const currentContentStr = view.state.doc.toString()

  if (newContentStr !== currentContentStr) {
    isUpdating = true

    const transactions = view.state.update({
      changes: {
        from: 0,
        to: view.state.doc.length,
        insert: newContentStr
      }
    })

    view.dispatch(transactions)
    isUpdating = false
  }
}

watch(() => props.content, () => {
  nextTick(() => {
    updateEditorContent()
  })
}, { deep: true })

watch(() => props.remoteUsers, () => {
  console.log('Remote users updated:', props.remoteUsers)
}, { deep: true })

watch(() => [props.lineOwners, props.userColors], () => {
  if (view) {
    updateLineOwnersInEditor()
  }
}, { deep: true })

onMounted(() => {
  createEditor()
})

onUnmounted(() => {
  if (view) {
    view.destroy()
    view = null
  }
})
</script>

<style scoped>
.code-editor-wrapper {
  height: 100%;
  overflow: hidden;
}

.codemirror-editor {
  height: 100%;
}

:deep(.cm-editor) {
  height: 100%;
  font-size: 14px;
}

:deep(.cm-line) {
  position: relative;
}
</style>
