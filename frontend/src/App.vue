<script setup>
import { computed, onMounted, ref } from 'vue'
import NewsCard from './components/NewsCard.vue'

const EMOJIS = {
  Science: '🔭',
  Santé: '💖',
  Environnement: '🌿',
  Solidarité: '🤝',
  Bénévolat: '🙌',
  Société: '🏡',
  Culture: '🎨',
  Sport: '🏅',
  Tech: '💡',
  Économie: '📈',
  Animaux: '🐾',
  Insolite: '🦄',
  Naissances: '👶',
  Mariages: '💍',
}

const data = ref(null)
const error = ref(false)
const selected = ref('Toutes')

onMounted(async () => {
  try {
    const res = await fetch(`/news.json?t=${Date.now()}`)
    if (!res.ok) throw new Error(res.statusText)
    data.value = await res.json()
  } catch {
    error.value = true
  }
})

const categories = computed(() => ['Toutes', ...(data.value?.categories ?? [])])

const articles = computed(() => {
  const list = data.value?.articles ?? []
  return selected.value === 'Toutes' ? list : list.filter((a) => a.category === selected.value)
})

const countFor = (cat) =>
  cat === 'Toutes'
    ? data.value?.articles.length ?? 0
    : data.value?.articles.filter((a) => a.category === cat).length ?? 0

const updatedAt = computed(() =>
  data.value
    ? new Intl.DateTimeFormat('fr-FR', { dateStyle: 'full', timeStyle: 'short' }).format(new Date(data.value.generatedAt))
    : '',
)

const petals = Array.from({ length: 14 }, (_, i) => ({
  left: `${(i * 37) % 100}%`,
  delay: `${(i * 1.7) % 14}s`,
  duration: `${12 + (i % 5) * 3}s`,
  size: `${10 + (i % 4) * 5}px`,
}))
</script>

<template>
  <div class="petals" aria-hidden="true">
    <span v-for="(p, i) in petals" :key="i" class="petal"
      :style="{ left: p.left, animationDelay: p.delay, animationDuration: p.duration, width: p.size, height: p.size }" />
  </div>

  <header class="hero">
    <div class="sun" aria-hidden="true" />
    <h1>La vie en rose</h1>
    <p class="tagline">Uniquement les bonnes nouvelles, cueillies chaque jour dans l'actualité 🌷</p>
    <p v-if="data" class="updated">Mis à jour le {{ updatedAt }}</p>
  </header>

  <main>
    <nav v-if="data" class="filters" aria-label="Catégories">
      <button
        v-for="cat in categories"
        :key="cat"
        :class="{ active: selected === cat }"
        :aria-pressed="selected === cat"
        @click="selected = cat"
      >
        <span v-if="cat !== 'Toutes'">{{ EMOJIS[cat] }}</span>
        {{ cat }}
        <small>{{ countFor(cat) }}</small>
      </button>
    </nav>

    <div v-if="error" class="state">
      <p>🌧️ Impossible de charger les nouvelles pour le moment.<br />Le soleil revient vite, promis !</p>
    </div>

    <div v-else-if="!data" class="state">
      <div class="loader" aria-label="Chargement" />
    </div>

    <p v-else-if="!articles.length" class="state">Pas encore de bonne nouvelle ici… mais ça ne saurait tarder ✨</p>

    <TransitionGroup v-else tag="section" name="bloom" class="grid">
      <NewsCard v-for="a in articles" :key="a.id" :article="a" :emoji="EMOJIS[a.category]" />
    </TransitionGroup>
  </main>

  <footer class="site-footer">
    <p>
      Fait avec 💗 · Sélection automatique par une IA locale
      <template v-if="data">({{ data.model }})</template>
      parmi les flux RSS de médias français.
    </p>
    <p>Les articles appartiennent à leurs éditeurs : cliquez pour les lire à la source.</p>
  </footer>
</template>

<style scoped>
.hero {
  position: relative;
  text-align: center;
  padding: 64px 16px 24px;
}

.sun {
  position: absolute;
  top: 18px;
  left: 50%;
  width: 220px;
  height: 220px;
  transform: translateX(-50%);
  border-radius: 50%;
  background: radial-gradient(circle, rgba(251, 191, 36, 0.35), rgba(251, 191, 36, 0) 70%);
  z-index: -1;
}

h1 {
  margin: 0;
  font-family: 'Pacifico', cursive;
  font-weight: 400;
  font-size: clamp(3rem, 9vw, 5.5rem);
  line-height: 1.2;
  background: linear-gradient(90deg, #ec5f9a, #f58bb5 40%, #fb923c 75%, #c084fc);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 6px 18px rgba(236, 95, 154, 0.25));
}

.tagline {
  margin: 10px auto 0;
  max-width: 560px;
  font-size: 1.15rem;
  font-weight: 600;
  color: var(--ink-soft);
}

.updated {
  margin: 8px 0 0;
  font-size: 0.85rem;
  color: var(--ink-soft);
  opacity: 0.8;
}

main {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 16px 48px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin: 12px 0 32px;
}

.filters button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border: 1px solid var(--card-border);
  border-radius: 999px;
  background: var(--card);
  color: var(--ink);
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s ease;
}

.filters button small {
  padding: 0 7px;
  border-radius: 999px;
  background: var(--rose-100);
  color: var(--rose-600);
  font-size: 0.75rem;
}

.filters button:hover { transform: translateY(-2px); }

.filters button.active {
  background: linear-gradient(135deg, var(--rose-500), #fb7185);
  border-color: transparent;
  color: white;
  box-shadow: 0 8px 20px -8px rgba(236, 95, 154, 0.7);
}

.filters button.active small { background: rgba(255, 255, 255, 0.25); color: white; }

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
  gap: 24px;
}

.bloom-enter-active { transition: all 0.4s ease; }
.bloom-enter-from { opacity: 0; transform: scale(0.95) translateY(12px); }
.bloom-leave-active { display: none; }

.state {
  display: grid;
  place-items: center;
  min-height: 240px;
  text-align: center;
  font-size: 1.1rem;
  color: var(--ink-soft);
}

.loader {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  border: 5px solid var(--rose-200);
  border-top-color: var(--rose-500);
  animation: spin 0.9s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

.site-footer {
  padding: 24px 16px 40px;
  text-align: center;
  font-size: 0.85rem;
  color: var(--ink-soft);
}

.site-footer p { margin: 4px 0; }

.petals {
  position: fixed;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
  z-index: -1;
}

.petal {
  position: absolute;
  top: -40px;
  border-radius: 150% 0 150% 0;
  background: linear-gradient(135deg, #fbcfe8, #f9a8d4);
  opacity: 0.55;
  animation: fall linear infinite;
}

@keyframes fall {
  0% { transform: translate(0, 0) rotate(0deg); }
  50% { transform: translate(60px, 55vh) rotate(200deg); }
  100% { transform: translate(-20px, 110vh) rotate(420deg); }
}

@media (prefers-reduced-motion: reduce) {
  .petal { display: none; }
  .loader { animation-duration: 3s; }
}
</style>
