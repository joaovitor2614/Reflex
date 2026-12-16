import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import AppLogo from '@/components/AppLogo.vue'

describe('AppLogo', () => {
  it('is decorative, since the name is written beside it', () => {
    const wrapper = mount(AppLogo)

    expect(wrapper.attributes('aria-hidden')).toBe('true')
    expect(wrapper.findAll('.seismic')).toHaveLength(2)
    expect(wrapper.findAll('.synthetic')).toHaveLength(2)
  })
})
