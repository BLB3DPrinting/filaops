/**
 * `npm run lint:i18n-report`: the main ESLint config, plus the
 * filaops/no-literal-string rule as a warning on every screen not yet
 * converted. Use it to see which literals are left and to pick the next page
 * group. CI does not run it.
 */
import baseConfig, { filaopsPlugin, I18N_IGNORES } from './eslint.config.js'
import { I18N_CONVERTED_PATHS } from './eslint-rules/i18n-converted-paths.js'

export default [
  ...baseConfig,
  {
    files: ['src/**/*.{js,jsx}'],
    ignores: [...I18N_IGNORES, ...I18N_CONVERTED_PATHS],
    plugins: { filaops: filaopsPlugin },
    rules: { 'filaops/no-literal-string': 'warn' },
  },
]
