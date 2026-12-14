import tseslint from 'typescript-eslint'

export default [
  { ignores: ['web/dist/**'] },
  ...tseslint.configs.recommended,
]
