/**
 * AuthenticatedShell — wraps the authenticated portion of the app with
 * ShellProvider. Mounted ABOVE BrowserRouter, so it cannot use Router-
 * dependent components directly.
 *
 * The Round 2 / Batch B GlobalHeader is mounted inside AppRoutes (which
 * IS inside the Router) so it can use useLocation / useNavigate.
 */
import React from 'react';
import { ShellProvider } from '../contexts/ShellContext';

const AuthenticatedShell = ({ children }) => {
  return <ShellProvider>{children}</ShellProvider>;
};

export default AuthenticatedShell;
