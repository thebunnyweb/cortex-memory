import { useRouter } from 'next/router'
import { useConfig } from 'nextra-theme-docs'

export default {
  logo: (
    <span style={{ fontWeight: 800, fontSize: '1.1rem', letterSpacing: '-0.02em' }}>
      ⚡ Cortex Memory
    </span>
  ),

  project: {
    link: 'https://github.com/thebunnyweb/cortex-memory',
  },

  docsRepositoryBase: 'https://github.com/thebunnyweb/cortex-memory/tree/main/docs-site',

  useNextSeoProps() {
    const { asPath } = useRouter()
    if (asPath === '/') return { titleTemplate: 'Cortex Memory — Universal AI Memory Layer' }
    return { titleTemplate: '%s — Cortex Memory' }
  },

  head() {
    const { frontMatter } = useConfig()
    return (
      <>
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <meta name="description" content={frontMatter.description || 'Universal pluggable memory layer for AI applications'} />
      </>
    )
  },

  primaryHue: 220,
  primarySaturation: 70,

  sidebar: {
    titleComponent({ title, type }) {
      if (type === 'separator') return <span style={{ opacity: 0.5 }}>{title}</span>
      return title
    },
    defaultMenuCollapseLevel: 2,
    toggleButton: true,
  },

  toc: {
    backToTop: true,
  },

  navigation: {
    prev: true,
    next: true,
  },

  footer: {
    text: (
      <span>
        MIT {new Date().getFullYear()} ©{' '}
        <a href="https://cortexmemory.ai" target="_blank">
          Cortex Memory
        </a>
      </span>
    ),
  },

  feedback: {
    content: 'Question? Give us feedback →',
    labels: 'feedback',
  },

  editLink: {
    text: 'Edit this page on GitHub →',
  },
}
