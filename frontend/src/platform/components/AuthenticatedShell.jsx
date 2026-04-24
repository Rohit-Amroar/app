/**
 * AuthenticatedShell — wraps the authenticated portion of the app with
 * ShellProvider and handles the global "access pending" redirect.
 *
 * This is a thin layout component that runs beneath ProtectedRoute. It never
 * blocks rendering on shell load (keeps legacy ModuleContext flow intact).
 */
import React from 'react';
import { ShellProvider } from '../contexts/ShellContext';

const AuthenticatedShell = ({ children }) => {
  return <ShellProvider>{children}</ShellProvider>;
};

export default AuthenticatedShell;
