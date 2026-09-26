<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  article: { type: Object, required: true },
  emoji: { type: String, default: '🌸' },
})

const imageFailed = ref(false)

const rtf = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' })
const relativeDate = computed(() => {
  const minutes = Math.round((new Date(props.article.published) - Date.now()) / 60000)
  if (Math.abs(minutes) < 60) return rtf.format(minutes, 'minute')
  const hours = Math.round(minutes / 60)
  if (Math.abs(hours) < 24) return rtf.format(hours, 'hour')
  return rtf.format(Math.round(hours / 24), 'day')
})
</script>

<template>
  <article class="card">
    <a :href="article.link" target="_blank" rel="noopener" class="cover" :aria-label="article.title">
      <img
        v-if="article.image && !imageFailed"
        :src="article.image"
        alt=""
        loading="lazy"
        referrerpolicy="no-referrer"
        @error="imageFailed = true"
      />
      <div v-else class="placeholder">{{ emoji }}</div>
      <span class="badge">{{ emoji }} {{ article.category }}</span>
    </a>

    <div class="body">
      <h2>
        <a :href="article.link" target="_blank" rel="noopener">{{ article.title }}</a>
      </h2>
      <p v-if="article.why" class="why">✿ {{ article.why }}</p>
      <p v-if="article.summary" class="summary">{{ article.summary }}</p>

      <footer>
        <span class="source">{{ article.source }}</span>
        <span class="dot">·</span>
        <time :datetime="article.published">{{ relativeDate }}</time>
        <span class="hearts" :title="`Positivité : ${article.score}/10`">
          {{ '♥'.repeat(Math.max(1, article.score - 5)) }}
        </span>
      </footer>
    </div>
  </article>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 24px;
  overflow: hidden;
  box-shadow: var(--shadow);
  backdrop-filter: blur(10px);
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.card:hover {
  transform: translateY(-4px) rotate(-0.3deg);
  box-shadow: 0 18px 40px -14px rgba(214, 61, 127, 0.45);
}

.cover {
  position: relative;
  display: block;
  aspect-ratio: 16 / 9;
  background: linear-gradient(135deg, var(--rose-200), var(--peach) 60%, var(--lavender));
  overflow: hidden;
}

.cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.5s ease;
}

.card:hover .cover img { transform: scale(1.04); }

.placeholder {
  display: grid;
  place-items: center;
  height: 100%;
  font-size: 4rem;
}

.badge {
  position: absolute;
  top: 12px;
  left: 12px;
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--rose-600);
  font-size: 0.8rem;
  font-weight: 800;
  box-shadow: 0 4px 12px -4px rgba(214, 61, 127, 0.4);
}

.body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
  padding: 18px 20px 16px;
}

h2 {
  margin: 0;
  font-size: 1.12rem;
  line-height: 1.35;
  font-weight: 800;
}

h2 a { text-decoration: none; }
h2 a:hover { color: var(--rose-600); }

.why {
  margin: 0;
  padding: 8px 12px;
  border-radius: 14px;
  background: var(--rose-100);
  color: var(--rose-600);
  font-size: 0.9rem;
  font-weight: 700;
}

@media (prefers-color-scheme: dark) {
  .why { color: var(--rose-200); }
  .badge { background: rgba(58, 24, 45, 0.92); color: var(--rose-200); }
}

.summary {
  margin: 0;
  color: var(--ink-soft);
  font-size: 0.95rem;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

footer {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: auto;
  padding-top: 6px;
  color: var(--ink-soft);
  font-size: 0.82rem;
}

.source { font-weight: 800; color: var(--ink); }

.hearts {
  margin-left: auto;
  color: var(--rose-500);
  letter-spacing: 1px;
}
</style>
