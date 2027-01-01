const angular = require('angular-eslint');
const tseslint = require('typescript-eslint');

module.exports = [
  {
    files: ['**/*.ts'],
    languageOptions: { parser: tseslint.parser },
    plugins: { '@angular-eslint': angular.tsPlugin },
    rules: {
      'no-debugger': 'error',
      'no-duplicate-imports': 'warn',
      '@angular-eslint/no-empty-lifecycle-method': 'warn',
      '@angular-eslint/use-lifecycle-interface': 'error',
    },
  },
  ...angular.configs.templateRecommended.map(config => ({
    ...config,
    files: ['**/*.html'],
  })),
];
