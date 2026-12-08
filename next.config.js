/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  outputFileTracingExcludes: {
    '*': [
      './evidence-vault/**',
      './apostille-mirror/**',
      './.venv/**',
      './.venv_test/**',
      './Apostilles/**',
      './📦 ARCHIVE/**',
      './recovered_evidence/**',
      './forensic_sandbox/**',
      './actor-repos/**',
      './apostille-archive-english/**',
      './MASTER_DOSSIER/**',
      './🏛️ EVIDENCE/**',
      './downloaded_apostilles/**',
      './actual/**',
      './*.tar.gz',
      './*.db',
    ],
  },
};

module.exports = nextConfig;
