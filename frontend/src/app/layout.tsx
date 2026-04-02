import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Microstock Automation',
  description: 'Automated image prompt generation and stock photo pipeline',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  )
}
