<template>
  <div class="typing">
    <span></span><span></span><span></span>
  </div>
</template>

<script setup lang="ts"></script>

<style scoped>
.typing {
  display: inline-flex;
  gap: 4px;
  padding: 10px 14px;
}
.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #c4c0b8;
  animation: blink 1.2s infinite both;
}
.typing span:nth-child(2) {
  animation-delay: 0.2s;
}
.typing span:nth-child(3) {
  animation-delay: 0.4s;
}
@keyframes blink {
  0%,
  80%,
  100% {
    opacity: 0.3;
  }
  40% {
    opacity: 1;
  }
}
</style>
