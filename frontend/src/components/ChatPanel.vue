<script setup lang="ts">
import { nextTick, ref, useTemplateRef, watch } from 'vue'
import { mdiSend } from '@mdi/js'

import AppLogo from '@/components/AppLogo.vue'
import { MAX_QUESTION, SUGGESTIONS } from '@/constants/chat'
import type { ChatMessage } from '@/typings/tie'

const props = defineProps<{ messages: ChatMessage[]; enabled: boolean; asking: boolean }>()
const emit = defineEmits<{ ask: [question: string] }>()

const draft = ref('')
const list = useTemplateRef<HTMLElement>('list')

function send(text = draft.value) {
  const question = text.trim()
  if (!question || !props.enabled || props.asking) return
  emit('ask', question)
  draft.value = ''
}

watch(
  () => [props.messages.length, props.asking],
  async () => {
    await nextTick()
    if (list.value) list.value.scrollTop = list.value.scrollHeight
  },
)
</script>

<template>
  <section class="chat" aria-label="Chat about the tie" data-testid="chat">
    <h2>Ask about this tie</h2>
    <p v-if="!enabled" class="muted" data-testid="chat-locked">
      The chat opens when the tie has finished. It explains what was done; it never changes the tie.
    </p>
    <div ref="list" class="messages" aria-live="polite">
      <div
        v-for="(message, index) in messages"
        :key="index"
        class="message"
        :class="message.role"
        data-testid="chat-message"
      >
        <AppLogo v-if="message.role === 'assistant'" class="avatar" />
        <p>{{ message.content }}</p>
      </div>
      <div v-if="asking" class="message assistant" data-testid="chat-thinking">
        <AppLogo class="avatar" />
        <p class="muted">Thinking…</p>
      </div>
    </div>
    <div v-if="enabled && !messages.length" class="suggestions">
      <v-btn
        v-for="text in SUGGESTIONS"
        :key="text"
        size="small"
        variant="tonal"
        :text="text"
        @click="send(text)"
      />
    </div>
    <form class="form" @submit.prevent="send()">
      <v-text-field
        v-model="draft"
        label="Your question"
        density="compact"
        hide-details
        :disabled="!enabled || asking"
        :maxlength="MAX_QUESTION"
        data-testid="chat-input"
      />
      <v-btn
        type="submit"
        :icon="mdiSend"
        variant="text"
        aria-label="Send"
        :disabled="!enabled || asking || !draft.trim()"
        data-testid="chat-send"
      />
    </form>
  </section>
</template>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-plot);
  background: var(--color-surface);
}

h2 {
  font-size: var(--font-size-md);
}

p {
  margin: 0;
}

.muted {
  color: var(--color-text-muted);
}

.messages {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--space-2);
  min-height: 0;
  max-height: var(--size-chat-messages);
  overflow-y: auto;
}

.message {
  display: flex;
  gap: var(--space-2);
  font-size: var(--font-size-sm);
}

.message.user {
  align-self: flex-end;
  max-width: 85%;
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-plot);
  background: var(--color-surface-sunken);
}

.avatar {
  flex: none;
  width: var(--space-6);
  height: var(--space-6);
}

.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.form {
  display: flex;
  align-items: center;
  gap: var(--space-1);
}
</style>
