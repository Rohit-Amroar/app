/**
 * /access-pending — shown to authenticated users who have zero enabled apps.
 *
 * Non-blocking: offers a logout option and shows admin contact guidance.
 */
import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Clock, LogOut, RefreshCw } from 'lucide-react';
import { Button } from '../../components/ui/button';
import { useShell } from '../contexts/ShellContext';

const AccessPendingPage = () => {
  const navigate = useNavigate();
  const { shell, refresh, loading } = useShell();

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    navigate('/', { replace: true });
    window.location.reload();
  };

  return (
    <div
      className="min-h-screen bg-gradient-to-br from-slate-50 to-indigo-50 flex items-center justify-center p-6"
      data-testid="access-pending-page"
    >
      <div className="max-w-lg w-full bg-white rounded-2xl shadow-sm border border-slate-200 p-8 text-center space-y-6">
        <div className="mx-auto w-20 h-20 rounded-full bg-indigo-50 flex items-center justify-center">
          <Clock className="w-10 h-10 text-indigo-500" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900" data-testid="access-pending-title">
            Access Pending
          </h1>
          <p className="mt-3 text-sm text-slate-600 leading-relaxed">
            Your account is active but your administrator has not yet granted
            you access to any apps. This is a one-time setup step. Please
            reach out to your administrator and ask them to assign you a license
            or enable an app for your account.
          </p>
        </div>

        {shell?.currentUser?.email && (
          <div className="text-xs text-slate-500 border-t border-slate-100 pt-4">
            Signed in as{' '}
            <span className="font-medium text-slate-700">
              {shell.currentUser.email}
            </span>
          </div>
        )}

        <div className="flex gap-3 justify-center">
          <Button
            variant="outline"
            onClick={() => refresh()}
            disabled={loading}
            data-testid="access-pending-refresh-btn"
          >
            <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Check again
          </Button>
          <Button
            variant="ghost"
            onClick={handleLogout}
            data-testid="access-pending-logout-btn"
          >
            <LogOut className="w-4 h-4 mr-2" />
            Sign out
          </Button>
        </div>
      </div>
    </div>
  );
};

export default AccessPendingPage;
