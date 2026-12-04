import {FormEvent, useState} from 'react';
import {request} from './api';

type AvatarProfile = {name: string; avatar_url?: string | null};
type SchoolProfile = AvatarProfile & {email: string; email_verified: boolean};

export function Avatar({profile, className}: {profile: AvatarProfile; className: string}) {
    const initials = profile.name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('');
    return <div className={className} aria-hidden="true">
        {profile.avatar_url ? <img src={profile.avatar_url} alt=""/> : initials}
    </div>;
}

export function SchoolVerification<T extends SchoolProfile>({user, token, onUpdate}: {
    user: T; token: string; onUpdate: (user: T) => void;
}) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');

    async function submit(confirm: boolean) {
        setBusy(true);
        setError('');
        setMessage('');
        try {
            if (confirm) {
                onUpdate(await request('/auth/verify-email', 'POST', {token}));
            } else {
                await request('/me/verification-email', 'POST');
                setMessage('Verification email sent. Check your inbox for the link.');
            }
        } catch (err) {
            setError((err as Error).message);
        } finally {
            setBusy(false);
        }
    }

    return <section className="activity-section">
        <h2>School email</h2>
        <p>{user.email} · {user.email_verified ? 'Verified' : 'Verification required'}</p>
        {!user.email_verified && <>
            <p>Verify your school email to publish services or request an appointment.</p>
            <div className="activity-actions">
                {token && <button className="primary" disabled={busy} onClick={() => submit(true)}>Confirm school email</button>}
                <button className="secondary" disabled={busy} onClick={() => submit(false)}>Send verification email</button>
            </div>
        </>}
        {error && <p className="error" role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}
    </section>;
}

export function ProfilePhoto<T extends AvatarProfile>({user, onUpdate}: {user: T; onUpdate: (user: T) => void}) {
    const [file, setFile] = useState<File | null>(null);
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');
    const [busy, setBusy] = useState(false);

    async function save(form?: HTMLFormElement) {
        setError('');
        setMessage('');
        setBusy(true);
        try {
            if (!form) {
                onUpdate(await request('/me/profile-image', 'DELETE'));
                setMessage('Profile photo removed.');
                return;
            }
            if (!file || file.size > 2 * 1024 * 1024) throw new Error('Choose a JPEG, PNG, or WebP photo under 2 MB.');
            const image = await new Promise<string>((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(String(reader.result).split(',')[1]);
                reader.onerror = () => reject(new Error('Could not read the selected photo.'));
                reader.readAsDataURL(file);
            });
            onUpdate(await request('/me/profile-image', 'PUT', {image}));
            form.reset();
            setFile(null);
            setMessage('Profile photo updated.');
        } catch (err) {
            setError((err as Error).message);
        } finally {
            setBusy(false);
        }
    }

    function upload(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        void save(event.currentTarget);
    }

    return <section className="activity-section">
        <Avatar profile={user} className="vendor-avatar"/>
        <form className="activity-form" onSubmit={upload}>
            <label>Profile photo (JPEG, PNG, or WebP, up to 2 MB)
                <input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy}
                    onChange={event => setFile(event.currentTarget.files?.[0] ?? null)}/>
            </label>
            <button className="secondary" disabled={busy || !file}>Upload photo</button>
        </form>
        {user.avatar_url && <button className="text-button" disabled={busy} onClick={() => save()}>Remove photo</button>}
        {error && <p className="error" role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}
    </section>;
}
