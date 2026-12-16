import { onBeforeUnmount, onMounted, shallowRef, type ShallowRef } from 'vue'

/** Current content size of an element, in whole pixels. */
export function useElementSize(target: Readonly<ShallowRef<HTMLElement | null>>) {
  const size = shallowRef({ width: 0, height: 0 })

  const observer = new ResizeObserver(([entry]) => {
    const width = Math.floor(entry!.contentRect.width)
    const height = Math.floor(entry!.contentRect.height)
    if (width !== size.value.width || height !== size.value.height) size.value = { width, height }
  })

  onMounted(() => target.value && observer.observe(target.value))
  onBeforeUnmount(() => observer.disconnect())

  return size
}
