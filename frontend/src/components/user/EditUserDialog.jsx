/**
 * EditUserDialog — Salesforce-style user profile editor.
 *
 * Lets an admin update first name, last name, email, hierarchy role, and
 * manager on an existing user. Capability (System Admin, Standard User, …)
 * is intentionally NOT exposed here — that lives entirely in the Permission
 * Sets tab, in line with the Salesforce model.
 */
import React, { useEffect, useState } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { Loader2 } from 'lucide-react';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '../ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../ui/select';

const API = process.env.REACT_APP_BACKEND_URL;
const NONE = '__none__';

const authHeader = () => ({
  Authorization: `Bearer ${localStorage.getItem('token')}`,
});

export default function EditUserDialog({ open, user, onClose, onSaved }) {
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [title, setTitle] = useState('');
  const [roleId, setRoleId] = useState(NONE);
  const [managerId, setManagerId] = useState(NONE);
  const [roles, setRoles] = useState([]);
  const [managers, setManagers] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || !user) return;
    setFirstName(user.first_name || '');
    setLastName(user.last_name || '');
    setEmail(user.email || '');
    setPhone(user.phone || '');
    setTitle(user.title || '');
    setRoleId(user.role_id || NONE);
    setManagerId(user.manager_id || NONE);

    (async () => {
      try {
        const [r, u] = await Promise.all([
          axios.get(`${API}/api/roles`, { headers: authHeader() }),
          axios.get(`${API}/api/users`, { headers: authHeader() }),
        ]);
        setRoles(Array.isArray(r.data) ? r.data : []);
        const others = (u.data || []).filter((x) => x.id !== user.id);
        setManagers(others);
      } catch (err) {
        // fall back to empty selectors — not fatal
      }
    })();
  }, [open, user]);

  const submit = async () => {
    if (!user) return;
    setSaving(true);
    try {
      const payload = {
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        email: email.trim(),
        phone,
        title,
        role_id: roleId === NONE ? '' : roleId,
        manager_id: managerId === NONE ? '' : managerId,
      };
      const res = await axios.patch(
        `${API}/api/users/${user.id}`,
        payload,
        { headers: authHeader() },
      );
      toast.success('User updated');
      onSaved?.(res.data?.user || null);
      onClose?.();
    } catch (err) {
      toast.error(
        err.response?.data?.detail || 'Failed to update user — please retry.',
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose?.()}>
      <DialogContent className="max-w-xl" data-testid="edit-user-dialog">
        <DialogHeader>
          <DialogTitle>Edit User</DialogTitle>
          <DialogDescription>
            Update profile and hierarchy assignment. Admin capability is
            managed separately under the Permission Sets tab.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-5 py-2">
          {/* Profile section */}
          <section>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Profile
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="edit-first-name">First name</Label>
                <Input
                  id="edit-first-name"
                  data-testid="edit-user-first-name"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="edit-last-name">Last name</Label>
                <Input
                  id="edit-last-name"
                  data-testid="edit-user-last-name"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                />
              </div>
              <div className="col-span-2">
                <Label htmlFor="edit-email">Email</Label>
                <Input
                  id="edit-email"
                  type="email"
                  data-testid="edit-user-email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="edit-phone">Phone</Label>
                <Input
                  id="edit-phone"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="edit-title">Job title</Label>
                <Input
                  id="edit-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
            </div>
          </section>

          {/* Hierarchy section */}
          <section>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Hierarchy <span className="text-slate-400">(controls record visibility)</span>
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Role</Label>
                <Select value={roleId} onValueChange={setRoleId}>
                  <SelectTrigger data-testid="edit-user-role">
                    <SelectValue placeholder="No role" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>— No hierarchy role —</SelectItem>
                    {roles.map((r) => (
                      <SelectItem key={r.id} value={r.id}>
                        {r.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label>Reports to</Label>
                <Select value={managerId} onValueChange={setManagerId}>
                  <SelectTrigger data-testid="edit-user-manager">
                    <SelectValue placeholder="No manager" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>— No manager —</SelectItem>
                    {managers.map((m) => (
                      <SelectItem key={m.id} value={m.id}>
                        {m.first_name} {m.last_name} — {m.email}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Need to grant admin or setup powers? Use the <strong>Permission Sets</strong> tab.
            </p>
          </section>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button
            onClick={submit}
            disabled={saving}
            className="bg-indigo-600 hover:bg-indigo-700"
            data-testid="edit-user-save-btn"
          >
            {saving ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : null}
            Save changes
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
