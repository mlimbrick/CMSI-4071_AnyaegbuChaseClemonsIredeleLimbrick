import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Search,
  ShoppingBag,
  UserRound,
  Plus,
  LogOut,
  Bell,
  MapPin,
  ArrowRight,
  Store,
  GraduationCap,
  X,
  Pencil,
  Trash2,
  Menu,
} from 'lucide-react';
import './style.css';
import { request, RequestError } from './api';
import { Moderation, PasswordReset, ReportForm } from './pilot';
import {
  Avatar,
  ProfileFollows,
  ProfilePhoto,
  readPhoto,
  SchoolVerification,
} from './profile';
import {
  Appointments,
  Availability,
  BookingForm,
  Notifications,
  Reviews,
} from './appointments';
type PublicProfile = {
  id: number;
  name: string;
  avatar_url?: string | null;
  role: string;
  campus: string;
  graduation_year?: number;
  business_name?: string;
  bio?: string;
};
type User = PublicProfile & {
  email: string;
  email_verified: boolean;
  can_moderate?: boolean;
};
type Listing = {
  id: number;
  vendor_id: number;
  vendor_name: string;
  owner_name?: string;
  campus: string;
  title: string;
  description: string;
  category: string;
  price: number;
  location: string;
  image: string;
  has_uploaded_photo?: boolean;
  active: boolean;
  duration_minutes?: number;
  moderated?: boolean;
};
const categories = [
  'All',
  'Beauty',
  'Fashion',
  'Tutoring',
  'Food',
  'Creative',
  'Services',
];
const photos: Record<string, string> = {
  Beauty:
    'https://images.unsplash.com/photo-1632345031435-8727f6897d53?w=700&q=85',
  Fashion:
    'https://images.unsplash.com/photo-1483985988355-763728e1935b?w=700&q=85',
  Tutoring:
    'https://images.unsplash.com/photo-1434030216411-0b793f4b4173?w=700&q=85',
  Food: 'https://images.unsplash.com/photo-1556911220-bff31c812dba?w=700&q=85',
  Creative:
    'https://images.unsplash.com/photo-1452860606245-08befc0ff44b?w=700&q=85',
  Services:
    'https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=700&q=85',
};
const demo: Listing[] = [
  {
    id: -1,
    vendor_id: -1,
    vendor_name: 'Polished by Mia',
    campus: 'LMU',
    title: 'Custom Gel Nail Sets',
    description:
      'Custom gel manicures, nail art and press-on sets. Made for your style and budget.',
    category: 'Beauty',
    price: 3500,
    location: 'Westchester, LA',
    image: photos.Beauty,
    active: true,
  },
  {
    id: -2,
    vendor_id: -2,
    vendor_name: 'Study with Sam',
    campus: 'LMU',
    title: 'Math & CS Tutoring',
    description:
      'One-on-one tutoring for calculus, Python and introductory programming.',
    category: 'Tutoring',
    price: 2500,
    location: 'LMU Library',
    image: photos.Tutoring,
    active: true,
  },
  {
    id: -3,
    vendor_id: -3,
    vendor_name: 'Secondhand Studio',
    campus: 'LMU',
    title: 'Curated Vintage Finds',
    description: 'Handpicked thrifted pieces, campus pickup available.',
    category: 'Fashion',
    price: 1800,
    location: 'On campus',
    image: photos.Fashion,
    active: true,
  },
  {
    id: -4,
    vendor_id: -4,
    vendor_name: 'Baked by Bri',
    campus: 'LMU',
    title: 'Fresh Baked Treat Boxes',
    description:
      'Cookies, brownies and small-batch treats for your study breaks.',
    category: 'Food',
    price: 1200,
    location: 'Westchester, LA',
    image: photos.Food,
    active: true,
  },
  {
    id: -5,
    vendor_id: -5,
    vendor_name: 'Frame by Frame',
    campus: 'LMU',
    title: 'Graduation Portraits',
    description: 'Affordable portrait sessions with edited digital photos.',
    category: 'Creative',
    price: 6500,
    location: 'LMU Campus',
    image: photos.Creative,
    active: true,
  },
  {
    id: -6,
    vendor_id: -6,
    vendor_name: 'Campus Care',
    campus: 'LMU',
    title: 'Dorm Room Organization',
    description: 'Refresh your space with a personalized organizing session.',
    category: 'Services',
    price: 3000,
    location: 'On campus',
    image: photos.Services,
    active: true,
  },
];
function PeopleResults({
  term,
  campus,
  onOpen,
}: {
  term: string;
  campus: string;
  onOpen: (person: PublicProfile) => void;
}) {
  const [people, setPeople] = useState<PublicProfile[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({ search: term });
    if (campus !== 'All campuses') query.set('campus', campus);
    const timer = window.setTimeout(async () => {
      try {
        const profiles = await request('/users?' + query);
        if (active) setPeople(profiles);
      } catch (err) {
        if (active) setError((err as Error).message);
      }
    }, 200);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [term, campus]);

  return (
    <section className="people-results" aria-label="People search results">
      <h3>People</h3>
      {error ? (
        <p role="alert">{error}</p>
      ) : people === null ? (
        <p role="status">Searching people…</p>
      ) : people.length === 0 ? (
        <p>No matching people.</p>
      ) : (
        <div className="people-grid">
          {people.map((person) => (
            <button
              className="person-result"
              key={person.id}
              onClick={() => onOpen(person)}
            >
              <Avatar className="vendor-avatar" profile={person} />
              <span>
                <strong>{person.name}</strong>
                <small>
                  {person.business_name ? person.business_name + ' · ' : ''}
                  {person.campus}
                </small>
              </span>
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

function App() {
  const [user, setUser] = useState<User | null>(null),
    [listings, setListings] = useState<Listing[]>([]),
    [myListings, setMyListings] = useState<Listing[]>([]),
    [search, setSearch] = useState(''),
    [category, setCategory] = useState('All'),
    [campus, setCampus] = useState('All campuses'),
    [view, setView] = useState('home'),
    [publicProfile, setPublicProfile] = useState<{
      person: PublicProfile;
      listings: Listing[];
    } | null>(null),
    [accountTab, setAccountTab] = useState('appointments'),
    [modal, setModal] = useState(''),
    [selected, setSelected] = useState<Listing | null>(null),
    [editing, setEditing] = useState<Listing | null>(null),
    [error, setError] = useState(''),
    [notice, setNotice] = useState(''),
    [loading, setLoading] = useState(false),
    [showMenu, setShowMenu] = useState(false),
    [apiAvailable, setApiAvailable] = useState(true);
  const readReset = () =>
    new URLSearchParams(window.location.hash.slice(1)).get('reset_password') ||
    '';
  const [resetToken, setResetToken] = useState(readReset);
  const readVerification = () =>
    new URLSearchParams(window.location.hash.slice(1)).get('verify_email') ||
    '';
  const [verificationToken, setVerificationToken] = useState(readVerification);
  function clearVerification() {
    window.history.replaceState(
      window.history.state,
      '',
      window.location.pathname + window.location.search,
    );
    setVerificationToken('');
  }
  useEffect(() => {
    const updateVerification = () => {
      setVerificationToken(readVerification());
      setResetToken(readReset());
    };
    window.addEventListener('hashchange', updateVerification);
    return () => window.removeEventListener('hashchange', updateVerification);
  }, []);
  useEffect(() => {
    if (verificationToken && user) setView('account');
  }, [verificationToken, user?.id]);
  useEffect(() => {
    if (resetToken) setModal('password-reset');
  }, [resetToken]);
  const [listingsError, setListingsError] = useState('');
  const [listingsLoading, setListingsLoading] = useState(false);
  const [listingAction, setListingAction] = useState<number | null>(null);
  const vendorLoad = useRef(0);
  const discoveryLoad = useRef(0);
  const [discoverLoading, setDiscoverLoading] = useState(true);
  const [refreshingServices, setRefreshingServices] = useState(false);
  async function refresh() {
    const load = ++discoveryLoad.current;
    setRefreshingServices(true);
    try {
      const results: Listing[] = await request('/listings');
      if (load === discoveryLoad.current) {
        setListings(results);
        setApiAvailable(true);
      }
    } catch {
      if (load === discoveryLoad.current) setApiAvailable(false);
    } finally {
      if (load === discoveryLoad.current) {
        setDiscoverLoading(false);
        setRefreshingServices(false);
      }
    }
  }
  async function refreshMine() {
    if (user?.role !== 'vendor') return;
    const load = ++vendorLoad.current;
    setListingsLoading(true);
    setListingsError('');
    try {
      const data = await request('/my/listings');
      if (load === vendorLoad.current) setMyListings(data);
    } catch (err) {
      if (load === vendorLoad.current) setListingsError((err as Error).message);
    } finally {
      if (load === vendorLoad.current) setListingsLoading(false);
    }
  }
  const authPending = useRef(false);
  const authStarted = useRef(false);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    refresh();
    // Remove tokens written by older versions of the app.
    for (const storage of ['localStorage', 'sessionStorage'] as const) {
      try {
        window[storage].removeItem('campus_token');
      } catch {
        /* Storage may be disabled. */
      }
    }
    request('/me')
      .then((sessionUser) => {
        if (!authStarted.current) setUser(sessionUser);
      })
      .catch((err) => {
        if (
          !authStarted.current &&
          !(err instanceof RequestError && err.status === 401)
        ) {
          setNotice('Could not check your session. Refresh the page to retry.');
        }
      });
  }, []);
  useEffect(() => {
    refreshMine();
  }, [user]);
  useEffect(() => {
    if (view !== 'discover') return;
    const refreshVisible = () => {
      if (document.visibilityState === 'visible') void refresh();
    };
    refreshVisible();
    document.addEventListener('visibilitychange', refreshVisible);
    const timer = window.setInterval(refreshVisible, 30_000);
    return () => {
      document.removeEventListener('visibilitychange', refreshVisible);
      window.clearInterval(timer);
    };
  }, [view]);
  const searchTerm = search.trim();
  const all = [...listings, ...demo],
    filtered = all.filter(
      (l) =>
        (category === 'All' || l.category === category) &&
        (campus === 'All campuses' || l.campus === campus) &&
        [l.title, l.description, l.vendor_name, l.owner_name, l.category]
          .join(' ')
          .toLowerCase()
          .includes(searchTerm.toLowerCase()),
    );
  async function logout() {
    setLoggingOut(true);
    try {
      await request('/auth/logout', 'POST');
      setUser(null);
      ++vendorLoad.current;
      setListingsLoading(false);
      setListingsError('');
      setMyListings([]);
      setAccountTab('appointments');
      go('home');
      setNotice('You have logged out.');
    } catch (err) {
      setNotice(`Could not log out. ${(err as Error).message}`);
    } finally {
      setLoggingOut(false);
    }
  }
  function openAuth() {
    setError('');
    setModal('auth');
  }
  function closeModal() {
    if (authPending.current) return;
    if (modal === 'password-reset' && resetToken) {
      clearVerification();
      setResetToken('');
    }
    setModal('');
    setError('');
    setEditing(null);
  }
  async function authSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (authPending.current) return;
    authPending.current = true;
    authStarted.current = true;
    setError('');
    setNotice('');
    setLoading(true);

    const form = new FormData(e.currentTarget);
    const credentials = {
      email: String(form.get('email')).trim(),
      password: form.get('password'),
      remember: form.has('remember'),
    };
    const registering = modal === 'register';
    const year = form.get('graduation_year');
    const body = registering
      ? {
          ...credentials,
          name: [form.get('first_name'), form.get('last_name')]
            .map((name) => String(name).trim())
            .join(' '),
          role: form.get('role'),
          campus: form.get('campus'),
          graduation_year: year ? Number(year) : null,
          business_name:
            form.get('role') === 'vendor'
              ? String(form.get('business_name')).trim() || null
              : null,
        }
      : credentials;

    try {
      const result = await request(
        registering ? '/auth/register' : '/auth/login',
        'POST',
        body,
      );
      if (typeof result.user?.id !== 'number')
        throw new Error('The server returned an unexpected sign-in response.');
      const sessionUser = await request('/me');
      if (sessionUser.id !== result.user.id)
        throw new Error('Could not confirm your sign-in. Please try again.');
      setUser(sessionUser);
      if (registering || verificationToken) go('account');
      else if (view !== 'public-profile') go('discover');
      authPending.current = false;
      closeModal();
      setNotice(
        registering
          ? result.verification_sent
            ? 'Check your inbox to verify your school email.'
            : 'Account created. Send a verification email from My m4rk3t.'
          : 'Welcome to m4rk3t!',
      );
    } catch (err) {
      const message =
        err instanceof RequestError &&
        err.status === 401 &&
        err.message === 'Please log in'
          ? 'Your browser did not keep the session. Allow cookies for this site and log in again.'
          : (err as Error).message;
      setError(message);
    } finally {
      authPending.current = false;
      setLoading(false);
    }
  }
  async function listingSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError('');
    setLoading(true);
    const action = (
      (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    )?.value;
    const form = new FormData(e.currentTarget);
    const body = {
      title: String(form.get('title')).trim(),
      description: String(form.get('description')).trim(),
      category: form.get('category'),
      price: Math.round(Number(form.get('price')) * 100),
      location: String(form.get('location')).trim(),
      active: action === 'publish' || editing?.active === true,
      duration_minutes: Number(form.get('duration_minutes')),
    };
    try {
      const file = form.get('photo');
      const selectedPhoto = file instanceof File && file.size ? file : null;
      if (
        action === 'publish' &&
        !editing?.has_uploaded_photo &&
        !selectedPhoto
      ) {
        throw new Error('Upload a service photo before publishing.');
      }
      const photo = selectedPhoto ? await readPhoto(selectedPhoto) : undefined;
      const saved: Listing = await request(
        editing ? `/listings/${editing.id}` : '/listings',
        editing ? 'PUT' : 'POST',
        { ...body, photo },
      );
      closeModal();
      await Promise.all([refresh(), refreshMine()]);
      setNotice(
        saved.active
          ? 'Your service is live on Discover.'
          : 'Saved as hidden. Publish it from Vendor studio when you’re ready.',
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }
  async function updateListingVisibility(listing: Listing) {
    setListingAction(listing.id);
    try {
      await request(`/listings/${listing.id}/visibility`, 'PATCH', {
        active: !listing.active,
      });
      await Promise.all([refresh(), refreshMine()]);
      setNotice(listing.active ? 'Listing hidden.' : 'Listing published.');
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setListingAction(null);
    }
  }
  async function removeListing(id: number) {
    if (!confirm('Delete this listing?')) return;
    setListingAction(id);
    try {
      await request('/listings/' + id, 'DELETE');
      await Promise.all([refresh(), refreshMine()]);
      setNotice('Listing deleted.');
    } catch (err) {
      setNotice((err as Error).message);
    } finally {
      setListingAction(null);
    }
  }
  async function profileSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    const f = new FormData(e.currentTarget);
    try {
      const u = await request('/me/profile', 'PATCH', {
        name: f.get('name'),
        business_name: f.get('business_name') || '',
        bio: f.get('bio'),
      });
      setUser(u);
      closeModal();
      setNotice('Profile saved.');
      await refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }
  const money = (n: number) =>
    new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: n % 100 ? 2 : 0,
    }).format(n / 100);

  useEffect(() => {
    if (!modal) return;
    const previous = document.activeElement as HTMLElement | null;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeModal();
      if (e.key === 'Tab') {
        const nodes = Array.from(
          document.querySelectorAll<HTMLElement>(
            '.modal button,.modal input,.modal select,.modal textarea',
          ),
        ).filter((n) => !n.hasAttribute('disabled'));
        const first = nodes[0],
          last = nodes[nodes.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    document.querySelector<HTMLElement>('.modal input,.modal button')?.focus();
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = '';
      previous?.focus();
    };
  }, [modal]);
  function openBusiness() {
    if (user?.role === 'vendor') {
      go('dashboard');
      return;
    }
    setError('');
    setModal(user ? 'business' : 'register');
  }

  async function businessSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (authPending.current) return;
    authPending.current = true;
    setLoading(true);
    setError('');
    const form = new FormData(event.currentTarget);
    try {
      const updated: User = await request('/me/business', 'POST', {
        business_name: String(form.get('business_name')).trim(),
      });
      setUser(updated);
      authPending.current = false;
      closeModal();
      go('dashboard');
      setNotice('Your storefront is ready.');
    } catch (err) {
      setError((err as Error).message);
    } finally {
      authPending.current = false;
      setLoading(false);
    }
  }

  function go(next: string) {
    setView(next);
    setShowMenu(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  async function openVendor(l: Listing) {
    setError('');
    try {
      const data =
        l.id < 0
          ? {
              vendor: {
                id: l.vendor_id,
                name: l.vendor_name,
                business_name: l.vendor_name,
                email: '',
                role: 'vendor',
                campus: l.campus,
                bio: l.description,
              },
              listings: demo.filter((x) => x.vendor_id === l.vendor_id),
            }
          : await request('/vendors/' + l.vendor_id);
      setPublicProfile({ person: data.vendor, listings: data.listings });
      closeModal();
      go('public-profile');
    } catch (err) {
      setError((err as Error).message);
    }
  }
  async function openPerson(person: PublicProfile) {
    try {
      if (person.role === 'vendor') {
        const data = await request('/vendors/' + person.id);
        setPublicProfile({ person: data.vendor, listings: data.listings });
      } else {
        const profile = await request('/users/' + person.id);
        setPublicProfile({ person: profile, listings: [] });
      }
      go('public-profile');
    } catch (err) {
      setNotice((err as Error).message);
    }
  }

  const card = (l: Listing) => (
    <article className="listing" key={l.id}>
      <button
        className="card-open"
        onClick={() => {
          setSelected(l);
          setModal('detail');
        }}
      >
        <div className="listing-image">
          {l.image && <img src={l.image} alt="" loading="lazy" />}
          <span className="category-tag">{l.category}</span>
          {l.id < 0 && <span className="example-tag">Example</span>}
        </div>
        <div className="listing-body">
          <span className="business-label">{l.vendor_name}</span>
          <div className="listing-title">
            <h3>{l.title}</h3>
            <strong>{money(l.price)}</strong>
          </div>
          <p>{l.description}</p>
          <div className="listing-footer">
            <MapPin size={14} />
            {l.campus}
            <span>
              View service <ArrowRight size={14} />
            </span>
          </div>
        </div>
      </button>
    </article>
  );
  return (
    <>
      <header>
        <div className="shell nav">
          <button
            className="brand"
            onClick={() => go('home')}
            aria-label="m4rk3t home"
          >
            <span className="brand-icon">
              <ShoppingBag size={25} />
            </span>
            m4rk3t<span className="brand-dot">✦</span>
          </button>
          <nav
            aria-label="Main navigation"
            className={showMenu ? 'nav-links open' : 'nav-links'}
          >
            <button
              className={
                view === 'account' || view === 'dashboard' ? 'active' : ''
              }
              onClick={() => (user ? go('account') : openAuth())}
            >
              My m4rk3t
            </button>
            <button
              className={
                view === 'discover' || view === 'public-profile' ? 'active' : ''
              }
              onClick={() => go('discover')}
            >
              Discover
            </button>
            {user?.can_moderate && (
              <button onClick={() => go('moderation')}>Moderation</button>
            )}
            {user?.role === 'vendor' && (
              <button
                className={view === 'dashboard' ? 'active' : ''}
                onClick={() => go('dashboard')}
              >
                Vendor studio
              </button>
            )}
          </nav>
          <div className="nav-actions">
            {user ? (
              <>
                <button
                  className="user-button"
                  aria-label="My account"
                  onClick={() => go('account')}
                >
                  <UserRound size={17} />
                  <span>{user.name}</span>
                </button>
                <button
                  className="icon-btn"
                  aria-label="Notifications"
                  onClick={() => {
                    setAccountTab('notifications');
                    go('account');
                  }}
                >
                  <Bell size={18} />
                </button>
                <button
                  className="icon-btn"
                  aria-label="Log out"
                  disabled={loggingOut}
                  onClick={logout}
                >
                  <LogOut size={18} />
                </button>
              </>
            ) : (
              <>
                <button className="signin" onClick={openAuth}>
                  Log in
                </button>
                <button
                  className="primary small"
                  onClick={() => {
                    setError('');
                    setModal('register');
                  }}
                >
                  Sign up <ArrowRight size={15} />
                </button>
              </>
            )}
            <button
              className="mobile-menu"
              aria-label="Toggle navigation"
              aria-expanded={showMenu}
              onClick={() => setShowMenu(!showMenu)}
            >
              <Menu />
            </button>
          </div>
        </div>
      </header>
      {notice && (
        <div className="toast" role="status">
          {notice}
          <button
            aria-label="Dismiss notification"
            onClick={() => setNotice('')}
          >
            <X size={16} />
          </button>
        </div>
      )}
      <main>
        {view === 'moderation' && user?.can_moderate && (
          <Moderation onChange={refresh} />
        )}
        {verificationToken && !user && (
          <section className="shell activity-section">
            <h2>Verify your school email</h2>
            <p>Log in with the account this link was sent to.</p>
            <button className="primary" onClick={openAuth}>
              Log in to verify email
            </button>
          </section>
        )}
        {view === 'home' && (
          <>
            <section className="hero">
              <div className="shell hero-grid">
                <div className="hero-copy">
                  <div className="eyebrow">
                    A LITTLE CLOSER. A LITTLE MORE LOCAL.
                  </div>
                  <h1>
                    Big talent.
                    <br />
                    Small campus.
                    <br />
                    <em>Your m4rk3t.</em>
                  </h1>
                  <p>
                    Connecting college students with on-campus, student-run
                    businesses. Find your next favorite service, right where you
                    belong.
                  </p>
                  <div className="hero-actions">
                    <button className="primary" onClick={() => go('discover')}>
                      Discover your campus <ArrowRight size={18} />
                    </button>
                    <button
                      className="text-button"
                      onClick={() => {
                        setError('');
                        setModal('register');
                      }}
                    >
                      Make your mark <ArrowRight size={18} />
                    </button>
                  </div>
                  <div className="hero-foot">
                    <GraduationCap size={21} />
                    <span>Student talent. Campus connections.</span>
                  </div>
                </div>
                <div className="hero-visual">
                  <span className="photo-number">
                    01 / THE CAMPUS COMMUNITY
                  </span>
                  <img
                    src="https://images.unsplash.com/photo-1523240795612-9a054b0db644?w=1200&q=85"
                    alt="Students sharing ideas together on campus"
                  />
                  <div className="photo-caption">
                    <span>
                      Good things happen
                      <br />
                      <em>when we connect.</em>
                    </span>
                    <span className="caption-star" aria-hidden="true" />
                  </div>
                </div>
              </div>
            </section>
            <div className="ticker">
              <span>STUDENT OWNED</span>✦<span>CAMPUS GROWN</span>✦
              <span>LOCAL BY NATURE</span>✦<span>MADE FOR YOU</span>
            </div>
            <section className="shell home-preview">
              <div className="section-heading">
                <div className="section-kicker">YOUR CAMPUS, REIMAGINED</div>
                <h2>A few local favorites.</h2>
                <p>Meet the kinds of businesses you can find on m4rk3t.</p>
              </div>
              <div className="cards">{demo.slice(0, 3).map(card)}</div>
              <button className="secondary" onClick={() => go('discover')}>
                Explore all services <ArrowRight size={17} />
              </button>
            </section>
            <section className="sell-banner">
              <div className="shell banner-inner">
                <div>
                  <span className="eyebrow">FOR THE DOERS & THE DREAMERS</span>
                  <h2>
                    Your side hustle.
                    <br />
                    Someone’s new favorite.
                  </h2>
                  <p>
                    Advertise your business and grow your on-campus clientele.
                  </p>
                </div>
                <button className="white-button" onClick={openBusiness}>
                  Create your storefront <ArrowRight size={18} />
                </button>
              </div>
            </section>
          </>
        )}
        {view === 'discover' && (
          <section className="shell discover">
            <div className="discover-hero">
              <div className="section-kicker">THE GOOD STUFF IS CLOSE BY</div>
              <h1>
                Discover your
                <br />
                <em>campus community.</em>
              </h1>
              <p>Find a service. Meet a creator. Support a student.</p>
              <div className="searchbox">
                <Search size={22} />
                <input
                  type="search"
                  aria-label="Search people, businesses, or services"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search people, businesses, or services…"
                />
              </div>
            </div>
            <div className="market" id="market">
              <div className="section-heading horizontal">
                <div>
                  <div className="section-kicker">
                    ON CAMPUS & ON YOUR RADAR
                  </div>
                  <h2>Find your people.</h2>
                </div>
                <label className="filterbox">
                  <MapPin size={17} />
                  <select
                    aria-label="Filter by campus"
                    value={campus}
                    onChange={(e) => setCampus(e.target.value)}
                  >
                    <option>All campuses</option>
                    <option>LMU</option>
                    <option disabled>USC — coming soon</option>
                    <option disabled>UCLA — coming soon</option>
                  </select>
                </label>
              </div>
              <p className="demo-note">Expanding to other campuses soon.</p>
              {searchTerm && (
                <PeopleResults
                  key={JSON.stringify([searchTerm, campus])}
                  term={searchTerm}
                  campus={campus}
                  onOpen={openPerson}
                />
              )}
              <div className="chips" aria-label="Service categories">
                {categories.map((c) => (
                  <button
                    key={c}
                    aria-pressed={category === c}
                    className={category === c ? 'chip active' : 'chip'}
                    onClick={() => setCategory(c)}
                  >
                    {c}
                  </button>
                ))}
                <span className="count">
                  {filtered.length}{' '}
                  {filtered.length === 1 ? 'service' : 'services'}
                </span>
                {(searchTerm ||
                  category !== 'All' ||
                  campus !== 'All campuses') && (
                  <button
                    className="text-button"
                    onClick={() => {
                      setSearch('');
                      setCategory('All');
                      setCampus('All campuses');
                    }}
                  >
                    Clear filters
                  </button>
                )}
                <button
                  className="text-button"
                  disabled={refreshingServices}
                  onClick={refresh}
                >
                  Refresh services
                </button>
              </div>
              {discoverLoading && <p role="status">Loading live services…</p>}
              {!apiAvailable && (
                <p role="alert">
                  Live services couldn’t be refreshed. Use Refresh services to
                  try again.
                </p>
              )}
              <div className="cards">{filtered.map(card)}</div>
              {filtered.length === 0 && (
                <div className="empty">
                  <Search />
                  <h3>No matching services.</h3>
                  <p>Try a different keyword or campus.</p>
                </div>
              )}
              <p className="demo-note">
                Cards labeled “Example” illustrate the marketplace and aren’t
                real businesses.
              </p>
            </div>
          </section>
        )}
        {view === 'account' && user && (
          <section className="shell profile-page">
            <aside className="profile-sidebar">
              <Avatar className="profile-avatar" profile={user} />
              <div className="section-kicker">YOUR LITTLE CORNER</div>
              <h1>{user.name}</h1>
              <span className="role-label">
                {user.role === 'vendor'
                  ? 'Student & business owner'
                  : 'Campus community member'}
              </span>
              <p>
                {user.bio ||
                  'A little introduction goes a long way. Tell your campus about yourself.'}
              </p>
              <p className="detail-location">
                <MapPin size={16} />
                {user.campus}
                {user.graduation_year
                  ? ` · Class of ${user.graduation_year}`
                  : ''}
              </p>
              <button
                className="secondary"
                onClick={() => {
                  setError('');
                  setModal('profile');
                }}
              >
                <Pencil size={15} /> Edit profile
              </button>
              <div className="profile-actions">
                <button className="text-button" onClick={openBusiness}>
                  {user.role === 'vendor'
                    ? 'Manage my business'
                    : 'Create a business'}{' '}
                  <ArrowRight size={16} />
                </button>
                <button className="text-button" onClick={() => go('discover')}>
                  Shop services <ArrowRight size={16} />
                </button>
              </div>
            </aside>
            <div className="profile-main">
              <ProfileFollows
                key={user.id}
                profileId={user.id}
                viewerId={user.id}
                onLogIn={openAuth}
              />
              <SchoolVerification
                key={user.id}
                user={user}
                token={verificationToken}
                onUpdate={(updated) => {
                  setUser(updated);
                  clearVerification();
                  setNotice('School email verified.');
                }}
              />
              <div className="tabs" role="tablist" aria-label="Your activity">
                <button
                  role="tab"
                  aria-selected={accountTab === 'appointments'}
                  className={accountTab === 'appointments' ? 'active' : ''}
                  onClick={() => setAccountTab('appointments')}
                >
                  My appointments
                </button>
                {user.role === 'vendor' && (
                  <button
                    role="tab"
                    aria-selected={accountTab === 'bookings'}
                    className={accountTab === 'bookings' ? 'active' : ''}
                    onClick={() => setAccountTab('bookings')}
                  >
                    My bookings
                  </button>
                )}
                <button
                  role="tab"
                  aria-selected={accountTab === 'notifications'}
                  className={accountTab === 'notifications' ? 'active' : ''}
                  onClick={() => setAccountTab('notifications')}
                >
                  Notifications
                </button>
              </div>
              <div role="tabpanel">
                {accountTab === 'notifications' ? (
                  <Notifications key={user.id} />
                ) : (
                  <Appointments
                    key={accountTab}
                    asVendor={accountTab === 'bookings'}
                  />
                )}
              </div>
            </div>
          </section>
        )}
        {view === 'public-profile' && publicProfile && (
          <section className="shell profile-page">
            <aside className="profile-sidebar">
              <button className="text-button" onClick={() => go('discover')}>
                ← Back to Discover
              </button>
              <Avatar
                className="profile-avatar"
                profile={publicProfile.person}
              />
              <h1>
                {publicProfile.person.business_name ||
                  publicProfile.person.name}
              </h1>
              {publicProfile.person.business_name &&
                publicProfile.person.business_name !==
                  publicProfile.person.name && (
                  <p>{publicProfile.person.name}</p>
                )}
              <span className="role-label">
                {publicProfile.person.id < 0
                  ? 'Example business'
                  : publicProfile.person.role === 'vendor'
                    ? 'Student-run business'
                    : 'Campus community member'}
              </span>
              {publicProfile.person.bio && <p>{publicProfile.person.bio}</p>}
              <p className="detail-location">
                <MapPin size={16} />
                {publicProfile.person.campus}
                {publicProfile.person.graduation_year
                  ? ` · Class of ${publicProfile.person.graduation_year}`
                  : ''}
              </p>
            </aside>
            <div className="profile-main">
              {publicProfile.person.id > 0 && (
                <ProfileFollows
                  key={`${publicProfile.person.id}:${user?.id}`}
                  profileId={publicProfile.person.id}
                  viewerId={user?.id}
                  onLogIn={openAuth}
                />
              )}
              {publicProfile.person.role === 'vendor' && (
                <>
                  <div className="service-heading">
                    <span>THE SERVICE MENU</span>
                    <h2>A little something for you.</h2>
                  </div>
                  {publicProfile.listings.map((l) => (
                    <div className="service-row" key={l.id}>
                      <div>
                        <span className="section-kicker">{l.category}</span>
                        <h3>{l.title}</h3>
                        <strong>From {money(l.price)}</strong>
                      </div>
                      <div>
                        <p>{l.description}</p>
                        <button
                          className="text-button"
                          onClick={() => {
                            setSelected(l);
                            setModal('detail');
                          }}
                        >
                          Service details <ArrowRight size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                  {!publicProfile.listings.length && (
                    <div className="empty">
                      This business hasn’t added services yet.
                    </div>
                  )}
                  {publicProfile.person.id > 0 && (
                    <Reviews
                      key={publicProfile.person.id}
                      vendorId={publicProfile.person.id}
                      canReport={user?.email_verified}
                    />
                  )}
                </>
              )}
              {publicProfile.person.id > 0 && user?.email_verified && (
                <ReportForm
                  key={publicProfile.person.id}
                  kind="profile"
                  id={publicProfile.person.id}
                />
              )}
            </div>
          </section>
        )}
        {view === 'dashboard' && user?.role === 'vendor' && (
          <section className="shell dashboard">
            <div className="dash-top">
              <div>
                <div className="section-kicker">THE VENDOR STUDIO</div>
                <h1>
                  Make room for
                  <br />
                  <em>your next big thing.</em>
                </h1>
                <p>
                  Welcome back, {user.name.split(' ')[0]}. Let’s grow your
                  corner of campus.
                </p>
              </div>
              <button
                className="primary"
                onClick={() => {
                  setEditing(null);
                  setError('');
                  setModal('listing');
                }}
              >
                <Plus size={18} /> Add a service
              </button>
            </div>
            <div className="stats">
              <div>
                <span>YOUR SERVICES</span>
                <strong>{myListings.length}</strong>
              </div>
              <div>
                <span>LIVE ON M4RK3T</span>
                <strong>
                  {myListings.filter((l) => l.active && !l.moderated).length}
                </strong>
              </div>
              <div>
                <span>YOUR CAMPUS</span>
                <strong>{user.campus}</strong>
              </div>
            </div>
            <div className="dash-header">
              <h2>Your storefront</h2>
              <button
                className="text-button"
                onClick={() => {
                  setError('');
                  setModal('profile');
                }}
              >
                <Pencil size={16} /> Edit profile
              </button>
            </div>
            <div className="profile-line">
              <Avatar className="vendor-avatar" profile={user} />
              <div>
                <h3>{user.business_name || user.name}</h3>
                <p>
                  {user.bio ||
                    'Introduce your business to the campus community.'}
                </p>
              </div>
            </div>
            <Availability services={myListings} />
            <div className="dash-header">
              <h2>Booking requests</h2>
              <button
                className="text-button"
                onClick={() => {
                  setAccountTab('bookings');
                  go('account');
                }}
              >
                Manage bookings <ArrowRight size={16} />
              </button>
            </div>
            <div className="dash-header">
              <h2>Your service menu</h2>
            </div>
            {!user.email_verified && (
              <p>
                Verify your school email in{' '}
                <button className="text-button" onClick={() => go('account')}>
                  My m4rk3t
                </button>{' '}
                before publishing new services.
              </p>
            )}
            {listingsError && (
              <div className="error" role="alert">
                {listingsError}{' '}
                <button className="text-button" onClick={refreshMine}>
                  Retry
                </button>
              </div>
            )}
            {listingsLoading && <p role="status">Loading your services…</p>}
            {myListings.length ? (
              <div className="manage-list">
                {myListings.map((l) => (
                  <div className="manage-item" key={l.id}>
                    {l.image && <img src={l.image} alt="" />}
                    <div className="manage-details">
                      <strong>{l.title}</strong>
                      <span>
                        {l.category} · {money(l.price)} ·{' '}
                        {l.moderated
                          ? 'Hidden by moderation'
                          : l.active
                            ? 'Live'
                            : 'Hidden'}
                      </span>
                    </div>
                    <button
                      aria-label={
                        (l.active
                          ? 'Hide'
                          : l.has_uploaded_photo
                            ? 'Publish'
                            : 'Add photo for') +
                        ' ' +
                        l.title
                      }
                      disabled={
                        listingAction !== null ||
                        (!l.active && !user.email_verified) ||
                        l.moderated
                      }
                      onClick={() => {
                        if (!l.active && !l.has_uploaded_photo) {
                          setEditing(l);
                          setError('');
                          setModal('listing');
                        } else void updateListingVisibility(l);
                      }}
                    >
                      {l.active
                        ? 'Hide'
                        : l.has_uploaded_photo
                          ? 'Publish'
                          : 'Add photo'}
                    </button>
                    <button
                      aria-label={'Edit ' + l.title}
                      disabled={listingAction !== null}
                      onClick={() => {
                        setEditing(l);
                        setError('');
                        setModal('listing');
                      }}
                    >
                      <Pencil size={18} />
                    </button>
                    <button
                      aria-label={'Delete ' + l.title}
                      disabled={listingAction !== null}
                      onClick={() => removeListing(l.id)}
                    >
                      <Trash2 size={18} />
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              !listingsLoading &&
              !listingsError && (
                <div className="empty">
                  <Store size={32} />
                  <h3>Every business starts somewhere.</h3>
                  <p>Add your first service to help your campus find you.</p>
                  <button
                    className="secondary"
                    onClick={() => setModal('listing')}
                  >
                    Create a service <Plus size={16} />
                  </button>
                </div>
              )
            )}
          </section>
        )}
      </main>
      <footer>
        <div className="shell footer-inner">
          <button className="brand" onClick={() => go('home')}>
            m4rk3t<span>✦</span>
          </button>
          <span>For your campus. By your campus.</span>
          <span>© 2026 m4rk3t</span>
        </div>
      </footer>
      {modal && (
        <div
          className="overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) closeModal();
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="m4rk3t dialog"
            tabIndex={-1}
          >
            <button
              aria-label="Close dialog"
              className="close"
              onClick={closeModal}
            >
              <X />
            </button>
            {modal === 'detail' && selected ? (
              <>
                {selected.image && (
                  <img
                    className="detail-image"
                    src={selected.image}
                    alt={selected.title}
                  />
                )}
                <div className="detail-content">
                  <span className="section-kicker">
                    {selected.category} · {selected.campus}
                  </span>
                  <h2>{selected.title}</h2>
                  {selected.id > 0 && (
                    <p>{selected.duration_minutes ?? 30} min</p>
                  )}
                  <strong className="detail-price">
                    From {money(selected.price)}
                  </strong>
                  <p>{selected.description}</p>
                  <p className="detail-location">
                    <MapPin size={17} />
                    {selected.location}
                  </p>
                  <div className="detail-vendor">
                    <span className="vendor-avatar">
                      {selected.vendor_name[0]}
                    </span>
                    <div>
                      <strong>{selected.vendor_name}</strong>
                      <small>Student-run business</small>
                    </div>
                  </div>
                  {error && (
                    <div className="error" role="alert">
                      {error}
                    </div>
                  )}
                  <button
                    className="primary full"
                    onClick={() => openVendor(selected)}
                  >
                    Visit business <ArrowRight size={17} />
                  </button>
                  {selected.id > 0 && user?.email_verified && (
                    <ReportForm
                      key={selected.id}
                      kind="listing"
                      id={selected.id}
                    />
                  )}
                  {selected.id < 0 ? (
                    <p className="demo-note">
                      Example service. Booking is unavailable.
                    </p>
                  ) : (
                    selected.vendor_id !== user?.id &&
                    (user?.email_verified ? (
                      <BookingForm
                        key={selected.id}
                        listingId={selected.id}
                        onBooked={() => {
                          closeModal();
                          setAccountTab('appointments');
                          go('account');
                          setNotice('Appointment request sent.');
                        }}
                      />
                    ) : user ? (
                      <button
                        className="secondary full"
                        onClick={() => {
                          closeModal();
                          go('account');
                        }}
                      >
                        Verify email to request an appointment
                      </button>
                    ) : (
                      <button className="secondary full" onClick={openAuth}>
                        Log in to request an appointment
                      </button>
                    ))
                  )}
                </div>
              </>
            ) : modal === 'password-reset' ? (
              <PasswordReset
                key={resetToken}
                token={resetToken}
                onComplete={() => {
                  ++vendorLoad.current;
                  setUser(null);
                  setMyListings([]);
                  setAccountTab('appointments');
                  go('home');
                  clearVerification();
                  setResetToken('');
                  openAuth();
                  setNotice('Password updated. Log in with your new password.');
                }}
              />
            ) : modal === 'auth' || modal === 'register' ? (
              <div className="form-wrap">
                <div className="section-kicker">JOIN THE COMMUNITY</div>
                <h2>
                  {modal === 'register'
                    ? 'Sign up to continue'
                    : 'Welcome back.'}
                </h2>
                <p>
                  {modal === 'register'
                    ? 'Find your people and discover what campus has to offer.'
                    : 'Your campus community is waiting.'}
                </p>
                <form key={modal} onSubmit={authSubmit} aria-busy={loading}>
                  {modal === 'register' && (
                    <>
                      <div className="form-row">
                        <label>
                          First name
                          <input
                            name="first_name"
                            autoComplete="given-name"
                            required
                            maxLength={49}
                          />
                        </label>
                        <label>
                          Last name
                          <input
                            name="last_name"
                            autoComplete="family-name"
                            required
                            maxLength={49}
                          />
                        </label>
                      </div>
                      <label>
                        I'm joining as
                        <select name="role">
                          <option value="customer">Student customer</option>
                          <option value="vendor">Student vendor</option>
                        </select>
                      </label>
                      <label>
                        Campus
                        <select name="campus">
                          <option>LMU</option>
                          <option disabled>USC — coming soon</option>
                          <option disabled>UCLA — coming soon</option>
                        </select>
                      </label>
                      <p className="demo-note">
                        Expanding to other campuses soon.
                      </p>
                      <label>
                        Graduation year (optional)
                        <select name="graduation_year" defaultValue="">
                          <option value="">Select a year</option>
                          {Array.from(
                            { length: 10 },
                            (_, i) => new Date().getFullYear() - 1 + i,
                          ).map((year) => (
                            <option key={year} value={year}>
                              {year}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Business name (vendors only)
                        <input
                          name="business_name"
                          maxLength={120}
                          placeholder="Your shop name"
                        />
                      </label>
                    </>
                  )}
                  <label>
                    School email
                    <input
                      type="email"
                      name="email"
                      autoComplete="username"
                      required
                      placeholder={
                        modal === 'register'
                          ? 'you@lion.lmu.edu'
                          : 'you@university.edu'
                      }
                    />
                  </label>
                  <label>
                    Password
                    <input
                      type="password"
                      name="password"
                      autoComplete={
                        modal === 'register'
                          ? 'new-password'
                          : 'current-password'
                      }
                      required
                      minLength={modal === 'register' ? 8 : 1}
                      maxLength={modal === 'register' ? 72 : undefined}
                    />
                  </label>
                  <label className="checkline">
                    <input name="remember" type="checkbox" /> Remember me on
                    this device for 7 days
                  </label>
                  {error && (
                    <div className="error" role="alert">
                      {error}
                    </div>
                  )}
                  <button className="primary full" disabled={loading}>
                    {loading
                      ? 'Please wait...'
                      : modal === 'register'
                        ? 'Create account'
                        : 'Log in'}{' '}
                    <ArrowRight size={17} />
                  </button>
                </form>
                {modal === 'auth' && (
                  <button
                    className="text-button"
                    disabled={loading}
                    onClick={() => setModal('password-reset')}
                  >
                    Forgot password?
                  </button>
                )}
                <div className="switch">
                  {modal === 'register'
                    ? 'Already have an account?'
                    : 'New to m4rk3t?'}{' '}
                  <button
                    disabled={loading}
                    onClick={() => {
                      setError('');
                      setModal(modal === 'register' ? 'auth' : 'register');
                    }}
                  >
                    {modal === 'register' ? 'Log in' : 'Sign up'}
                  </button>
                </div>
              </div>
            ) : modal === 'business' ? (
              <div className="form-wrap">
                <h2>Create a business</h2>
                <p>
                  Open a storefront and keep shopping with your existing
                  account.
                </p>
                <form onSubmit={businessSubmit} aria-busy={loading}>
                  <label>
                    Business name
                    <input
                      name="business_name"
                      required
                      minLength={2}
                      maxLength={120}
                    />
                  </label>
                  {error && (
                    <div className="error" role="alert">
                      {error}
                    </div>
                  )}
                  <button className="primary full" disabled={loading}>
                    {loading ? 'Creating…' : 'Create storefront'}
                  </button>
                </form>
              </div>
            ) : modal === 'listing' ? (
              <div className="form-wrap">
                <div className="section-kicker">VENDOR STUDIO</div>
                <h2>{editing ? 'Edit listing' : 'Create a listing'}</h2>
                <p>Share what you're offering with your campus community.</p>
                <form onSubmit={listingSubmit} aria-busy={loading}>
                  <label>
                    Listing title
                    <input
                      name="title"
                      defaultValue={editing?.title}
                      required
                      minLength={3}
                      maxLength={120}
                      placeholder="e.g. Custom gel nail sets"
                    />
                  </label>
                  <label>
                    Description
                    <textarea
                      name="description"
                      defaultValue={editing?.description}
                      required
                      minLength={5}
                      maxLength={1000}
                      rows={3}
                      placeholder="What makes your offering special?"
                    />
                  </label>
                  <div className="form-row">
                    <label>
                      Category
                      <select
                        name="category"
                        defaultValue={editing?.category || 'Beauty'}
                      >
                        {categories.slice(1).map((c) => (
                          <option key={c}>{c}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Starting price ($)
                      <input
                        name="price"
                        type="number"
                        min="0"
                        max="10000"
                        step="0.01"
                        required
                        defaultValue={
                          editing ? (editing.price / 100).toFixed(2) : ''
                        }
                        placeholder="25.00"
                      />
                    </label>
                  </div>
                  <label>
                    Duration (minutes)
                    <input
                      type="number"
                      name="duration_minutes"
                      min="10"
                      max="480"
                      defaultValue={editing?.duration_minutes ?? 30}
                      required
                    />
                  </label>
                  <label>
                    Pickup or service location
                    <input
                      name="location"
                      defaultValue={editing?.location}
                      required
                      minLength={2}
                      maxLength={120}
                      placeholder="e.g. LMU campus"
                    />
                  </label>
                  {editing?.image && (
                    <img
                      className="listing-photo-preview"
                      src={editing.image}
                      alt="Current service photo"
                    />
                  )}
                  <label>
                    {editing?.has_uploaded_photo
                      ? 'Replace service photo (optional)'
                      : 'Service photo (required to publish)'}
                    <input
                      name="photo"
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                    />
                    <small>JPEG, PNG, or WebP, up to 2 MB.</small>
                  </label>
                  {!user?.email_verified && !editing?.active && (
                    <p>
                      Verify your school email in My m4rk3t to publish this
                      service.
                    </p>
                  )}
                  {error && (
                    <div className="error" role="alert">
                      {error}
                    </div>
                  )}
                  {user?.email_verified &&
                    !editing?.active &&
                    !editing?.moderated && (
                      <button
                        className="primary full"
                        disabled={loading}
                        value="publish"
                      >
                        Publish to Discover <ArrowRight size={17} />
                      </button>
                    )}
                  <button
                    className="secondary full"
                    disabled={loading}
                    value="save"
                  >
                    {loading
                      ? 'Saving…'
                      : editing?.active
                        ? 'Save changes'
                        : 'Save as hidden'}
                  </button>
                </form>
              </div>
            ) : modal === 'profile' ? (
              <div className="form-wrap">
                <div className="section-kicker">YOUR STOREFRONT</div>
                <h2>Edit your profile</h2>
                {user && (
                  <ProfilePhoto
                    user={user}
                    onUpdate={(updated) =>
                      setUser((current) =>
                        current?.id === updated.id ? updated : current,
                      )
                    }
                  />
                )}
                <form onSubmit={profileSubmit}>
                  <label>
                    Your name
                    <input
                      name="name"
                      required
                      minLength={2}
                      maxLength={100}
                      defaultValue={user?.name}
                    />
                  </label>
                  {user?.role === 'vendor' && (
                    <label>
                      Business name
                      <input
                        name="business_name"
                        required
                        minLength={2}
                        defaultValue={user?.business_name || ''}
                      />
                    </label>
                  )}
                  <label>
                    About you
                    <textarea
                      name="bio"
                      maxLength={500}
                      rows={4}
                      defaultValue={user?.bio || ''}
                      placeholder="What do you create or offer?"
                    />
                  </label>
                  {error && (
                    <div className="error" role="alert">
                      {error}
                    </div>
                  )}
                  <button className="primary full" disabled={loading}>
                    Save profile
                  </button>
                </form>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById('root')!).render(<App />);
