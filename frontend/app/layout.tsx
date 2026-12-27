import type { Metadata } from 'next';
import './globals.css';
import { AuthProvider } from '@/lib/auth-context';
import { Navbar } from '@/components/layout/Navbar';
import { Footer } from '@/components/layout/Footer';

export const metadata: Metadata = {
  title: 'GameMatch AI — Personalized Game Discovery SaaS',
  description:
    'Tell us what you have played and how you felt. We tell you with confidence and plain-English reasons whether the next game is worth your time and money.',
  keywords: ['game recommendations', 'gaming AI', 'taste profile', 'personalized games', 'SaaS discovery'],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-background text-foreground antialiased selection:bg-indigo-500 selection:text-white flex flex-col justify-between">
        <AuthProvider>
          <Navbar />
          <main className="flex-grow">{children}</main>
          <Footer />
        </AuthProvider>
      </body>
    </html>
  );
}
