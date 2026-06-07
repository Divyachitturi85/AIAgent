import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuthStore } from '../stores';
import { motion } from 'framer-motion';
import { Bot } from 'lucide-react';

export function AuthCallback() {
  const [params] = useSearchParams();
  const { setTokens } = useAuthStore();
  const navigate = useNavigate();

  useEffect(() => {
    const token = params.get('token');
    const refresh = params.get('refresh');
    if (token && refresh) {
      setTokens(token, refresh);
      navigate('/', { replace: true });
    } else {
      navigate('/login?error=auth_failed', { replace: true });
    }
  }, [params, setTokens, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center">
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="text-center"
      >
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-accent-primary to-accent-secondary flex items-center justify-center mx-auto mb-4 shadow-glow-lg animate-pulse">
          <Bot className="w-8 h-8 text-white" />
        </div>
        <p className="text-text-primary font-semibold">Authenticating...</p>
        <p className="text-text-muted text-sm mt-1">Setting up your AI assistant</p>
      </motion.div>
    </div>
  );
}
