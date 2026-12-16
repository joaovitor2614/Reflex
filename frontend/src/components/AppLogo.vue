<!--
  The Reflex mark: a robot head whose two halves (seismic and synthetic) fit along one trace.
  Inline so its colors follow the theme tokens. Same geometry as assets/logo/*-symbol.svg.
-->
<template>
  <svg viewBox="0 0 256 256" aria-hidden="true">
    <path
      class="seismic"
      fill-rule="evenodd"
      d="M121,40H88C55,40 32,63 32,96V176C32,209 55,232 88,232H121V232C121,204 93,200 93,184C93,162 157,156 157,132C157,108 101,104 101,84C101,66 121,62 121,40ZM54,108a18,18 0 1 0 36,0a18,18 0 1 0 -36,0Z"
    />
    <path class="seismic" d="M22,112H16C11,112 8,115 8,120V160C8,165 11,168 16,168H22Z" />
    <path
      class="synthetic"
      fill-rule="evenodd"
      d="M135,40C135,62 115,66 115,84C115,104 171,108 171,132C171,156 107,162 107,184C107,200 135,204 135,232H168C201,232 224,209 224,176V96C224,63 201,40 168,40ZM174,108a18,18 0 1 0 36,0a18,18 0 1 0 -36,0Z"
    />
    <path
      class="synthetic"
      d="M234,112H240C245,112 248,115 248,120V160C248,165 245,168 240,168H234Z"
    />
  </svg>
</template>

<style scoped>
svg {
  width: var(--size-control);
  height: var(--size-control);
}

.seismic {
  fill: var(--color-seismic);
}

.synthetic {
  fill: var(--color-synthetic);
}
</style>
