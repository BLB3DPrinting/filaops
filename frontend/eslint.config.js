// For more info, see https://github.com/storybookjs/eslint-plugin-storybook#configuration-flat-config-format
import storybook from "eslint-plugin-storybook";

import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import { defineConfig, globalIgnores } from 'eslint/config'
import noLiteralString from './eslint-rules/no-literal-string.js'
import { I18N_CONVERTED_PATHS } from './eslint-rules/i18n-converted-paths.js'

// Local rules, no third-party plugin.
const filaopsPlugin = { rules: { 'no-literal-string': noLiteralString } }

// Tests and stories may hold literal text; the ratchet covers screens only.
const I18N_IGNORES = ['**/*.{test,spec}.{js,jsx}', '**/*.stories.{js,jsx}', '**/__tests__/**']

export default defineConfig([globalIgnores(['dist']), {
  files: ['**/*.{js,jsx}'],
  extends: [
    js.configs.recommended,
    reactHooks.configs.flat.recommended,
    reactRefresh.configs.vite,
  ],
  languageOptions: {
    ecmaVersion: 2020,
    globals: globals.browser,
    parserOptions: {
      ecmaVersion: 'latest',
      ecmaFeatures: { jsx: true },
      sourceType: 'module',
    },
  },
  rules: {
    'no-unused-vars': ['warn', {
      varsIgnorePattern: '^[A-Z_]',
      argsIgnorePattern: '^_',
      caughtErrorsIgnorePattern: '^_',
    }],
    'react-hooks/set-state-in-effect': 'warn',
    'react-hooks/immutability': 'warn',
    'react-hooks/preserve-manual-memoization': 'warn',
    'react-hooks/refs': 'warn',
    'react-refresh/only-export-components': 'warn',
  },
}, {
  files: ['src/**/*.{test,spec}.{js,jsx}'],
  languageOptions: {
    globals: {
      ...globals.browser,
      ...globals.node,
      ...globals.vitest,
    },
  },
}, {
  // i18n ratchet: literal UI text is an error in converted paths
  // (eslint-rules/i18n-converted-paths.js). Elsewhere the rule is off, so the
  // lint:ci warning budget is unchanged; `npm run lint:i18n-report` counts
  // what is left.
  files: I18N_CONVERTED_PATHS,
  ignores: I18N_IGNORES,
  plugins: { filaops: filaopsPlugin },
  rules: {
    'filaops/no-literal-string': 'error',
  },
}, ...storybook.configs["flat/recommended"]])

export { filaopsPlugin, I18N_IGNORES }
