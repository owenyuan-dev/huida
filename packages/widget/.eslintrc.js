module.exports = {
  extends: ['../../.eslintrc.js'],
  env: {
    browser: true,
    node: true,
    es2021: true
  },
  plugins: ['vue'],
  overrides: [
    {
      files: ['*.vue'],
      parser: 'vue-eslint-parser',
      parserOptions: {
        parser: '@typescript-eslint/parser',
        ecmaVersion: 2020,
        sourceType: 'module',
        extraFileExtensions: ['.vue']
      },
      extends: ['plugin:vue/recommended', 'eslint:recommended', 'plugin:@typescript-eslint/recommended', 'prettier'],
      rules: {
        'vue/multi-word-component-names': 'off'
      }
    }
  ]
};
