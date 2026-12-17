import { FormEvent, useEffect, useState } from 'react';
import { request } from './api';
import { ReportForm } from './pilot';

type Slot = {
  id: number;
  starts_at: string;
  ends_at?: string;
  reserved: boolean;
  shared: boolean;
  listing_ids: number[];
};
type Service = { id: number; title: string; duration_minutes?: number };
type Status =
  'requested' | 'confirmed' | 'declined' | 'cancelled' | 'completed';
type Booking = {
  id: number;
  service: string;
  starts_at: string;
  ends_at: string;
  listing_id: number | null;
  status: Status;
  other_name: string;
  rating: number | null;
};
type Review = {
  id: number;
  name: string;
  service: string;
  rating: number;
  comment: string;
};
type Notification = {
  id: number;
  message: string;
  created_at: string;
  read: boolean;
};

function formatTime(value: string) {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
}

function timeRange(start: string, end?: string) {
  if (!end) return formatTime(start);
  const endDate = new Date(end);
  const endLabel =
    new Date(start).toDateString() === endDate.toDateString()
      ? endDate.toLocaleTimeString(undefined, { timeStyle: 'short' })
      : formatTime(end);
  return formatTime(start) + ' – ' + endLabel;
}

function useRecords<T>(path: string) {
  const [records, setRecords] = useState<T[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const reload = () => setVersion((value) => value + 1);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    request(path)
      .then((data) => {
        if (active) setRecords(data);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [path, version]);

  return { records, error, loading, reload };
}

function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function Feedback({
  error,
  loading,
  retry,
}: {
  error: string;
  loading?: boolean;
  retry?: () => void;
}) {
  if (error)
    return (
      <div className="error" role="alert">
        {error}
        {retry && (
          <button className="text-button" onClick={retry}>
            Retry
          </button>
        )}
      </div>
    );
  return loading ? <p role="status">Loading…</p> : null;
}

export function Availability({ services }: { services: Service[] }) {
  const [selectedId, setSelectedId] = useState(0);
  const selected =
    services.find((service) => service.id === selectedId) ?? services[0];
  const { records, error, loading, reload } =
    useRecords<Slot>('/my/availability');
  const action = useAction();
  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const date = new Date(String(new FormData(form).get('starts_at')));
    void action.run(async () => {
      await request('/my/availability', 'POST', {
        listing_id: selected?.id,
        starts_at: date.toISOString(),
      });
      form.reset();
      reload();
    });
  }

  const slots = records.filter(
    (slot) => slot.shared || slot.listing_ids.includes(selected?.id),
  );
  return (
    <section className="activity-section">
      <h2>Service availability</h2>
      {!selected && <p>Add a service before choosing its available times.</p>}
      {selected && (
        <label>
          Service{' '}
          <select
            value={selected.id}
            disabled={action.busy}
            onChange={(event) => setSelectedId(Number(event.target.value))}
          >
            {services.map((service) => (
              <option key={service.id} value={service.id}>
                {service.title} ({service.duration_minutes ?? 30} min)
              </option>
            ))}
          </select>
        </label>
      )}
      {selected && (
        <>
          <form className="activity-form" onSubmit={add}>
            <label>
              Available date and time (local)
              <input type="datetime-local" name="starts_at" required />
            </label>
            <button className="secondary" disabled={action.busy}>
              Add time
            </button>
          </form>
          <Feedback error={action.error} />
          <Feedback error={error} loading={loading} retry={reload} />
          {!loading && !error && slots.length === 0 && (
            <p>No upcoming times. Add a time for customers to book.</p>
          )}
          {slots.map((slot) => (
            <div className="activity-row" key={slot.id}>
              <time dateTime={slot.starts_at}>
                {formatTime(slot.starts_at)}
                {slot.shared && ' · Shared time'}
              </time>
              {slot.reserved ? (
                <span>Reserved</span>
              ) : (
                <button
                  className="text-button"
                  disabled={action.busy}
                  onClick={() =>
                    action.run(async () => {
                      await request(
                        '/my/availability/' +
                          slot.id +
                          (slot.shared ? '' : '?listing_id=' + selected.id),
                        'DELETE',
                      );
                      reload();
                    })
                  }
                >
                  Remove
                </button>
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}

export function BookingForm({
  listingId,
  bookingId,
  onBooked,
}: {
  listingId: number;
  bookingId?: number;
  onBooked: () => void;
}) {
  const path = bookingId ? '/bookings/' + bookingId : '/listings/' + listingId;
  const { records, error, loading, reload } = useRecords<Slot>(
    path + '/availability',
  );
  const action = useAction();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const slot_id = Number(new FormData(event.currentTarget).get('slot_id'));
    void action.run(async () => {
      try {
        if (bookingId)
          await request(path + '/reschedule', 'PATCH', { slot_id });
        else
          await request('/bookings', 'POST', {
            listing_id: listingId,
            slot_id,
          });
      } catch (err) {
        reload();
        throw err;
      }
      onBooked();
    });
  }

  return (
    <section className="activity-section">
      <h3>{bookingId ? 'Request a new time' : 'Request an appointment'}</h3>
      <Feedback error={action.error} />
      <Feedback error={error} loading={loading} retry={reload} />
      {!loading &&
        !error &&
        (records.length ? (
          <form className="activity-form" onSubmit={submit}>
            <label>
              Available time
              <select name="slot_id" required defaultValue="">
                <option value="">Choose a time</option>
                {records.map((slot) => (
                  <option value={slot.id} key={slot.id}>
                    {timeRange(slot.starts_at, slot.ends_at)}
                  </option>
                ))}
              </select>
            </label>
            <button className="primary" disabled={action.busy}>
              Send request
            </button>
          </form>
        ) : (
          <p>No times are available right now.</p>
        ))}
    </section>
  );
}

function BookingRow({
  booking,
  asVendor,
  reload,
}: {
  booking: Booking;
  asVendor: boolean;
  reload: () => void;
}) {
  const action = useAction();
  const past = Date.parse(booking.starts_at) <= Date.now();
  const ended = Date.parse(booking.ends_at) <= Date.now();
  const [rescheduling, setRescheduling] = useState(false);
  const changeStatus = (status: Status) =>
    action.run(async () => {
      await request('/bookings/' + booking.id, 'PATCH', { status });
      reload();
    });
  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void action.run(async () => {
      await request('/bookings/' + booking.id + '/review', 'POST', {
        rating: Number(form.get('rating')),
        comment: form.get('comment'),
      });
      reload();
    });
  }

  return (
    <article className="activity-entry">
      <div className="activity-row">
        <div>
          <h3>{booking.service}</h3>
          <p>
            {booking.other_name} ·{' '}
            {timeRange(booking.starts_at, booking.ends_at)}
          </p>
        </div>
        <span className="booking-status">{booking.status}</span>
      </div>
      <div className="activity-actions">
        {asVendor && booking.status === 'requested' && (
          <>
            {!past && (
              <button
                className="secondary"
                disabled={action.busy}
                onClick={() => changeStatus('confirmed')}
              >
                Confirm
              </button>
            )}
            <button
              className="text-button"
              disabled={action.busy}
              onClick={() => changeStatus('declined')}
            >
              Decline
            </button>
          </>
        )}
        {((booking.status === 'requested' && !asVendor) ||
          (booking.status === 'confirmed' && !past)) && (
          <button
            className="text-button"
            disabled={action.busy}
            onClick={() => changeStatus('cancelled')}
          >
            Cancel appointment
          </button>
        )}
        {asVendor && ended && booking.status === 'confirmed' && (
          <button
            className="secondary"
            disabled={action.busy}
            onClick={() => changeStatus('completed')}
          >
            Mark complete
          </button>
        )}
        {!asVendor &&
          booking.listing_id &&
          !past &&
          ['requested', 'confirmed'].includes(booking.status) && (
            <button
              className="text-button"
              onClick={() => setRescheduling((value) => !value)}
            >
              {rescheduling ? 'Close time picker' : 'Reschedule'}
            </button>
          )}
      </div>
      {rescheduling && booking.listing_id && (
        <BookingForm
          listingId={booking.listing_id}
          bookingId={booking.id}
          onBooked={() => {
            setRescheduling(false);
            reload();
          }}
        />
      )}
      {!asVendor &&
        booking.status === 'completed' &&
        (booking.rating ? (
          <p>Your rating {booking.rating}/5</p>
        ) : (
          <form className="activity-form" onSubmit={review}>
            <label>
              Rating
              <select name="rating" defaultValue="" required>
                <option value="">Choose a rating</option>
                {[5, 4, 3, 2, 1].map((value) => (
                  <option key={value} value={value}>
                    {value}/5
                  </option>
                ))}
              </select>
            </label>
            <label>
              Review (optional)
              <textarea name="comment" maxLength={500} />
            </label>
            <button className="secondary" disabled={action.busy}>
              Post review
            </button>
          </form>
        ))}
      <Feedback error={action.error} />
    </article>
  );
}

export function Appointments({ asVendor }: { asVendor: boolean }) {
  const { records, error, loading, reload } = useRecords<Booking>(
    '/my/bookings?as_vendor=' + asVendor,
  );
  const upcoming = records.filter(
    (booking) =>
      Date.parse(booking.starts_at) > Date.now() &&
      ['requested', 'confirmed'].includes(booking.status),
  );
  const pending = asVendor
    ? upcoming.filter((booking) => booking.status === 'requested')
    : [];
  const scheduled = upcoming.filter((booking) => !pending.includes(booking));
  const history = records.filter((booking) => !upcoming.includes(booking));
  const render = (booking: Booking) => (
    <BookingRow
      key={booking.id}
      booking={booking}
      asVendor={asVendor}
      reload={reload}
    />
  );

  return (
    <section className="activity-section">
      <div className="activity-row">
        <h2>{asVendor ? 'Booking requests' : 'My appointments'}</h2>
        <button className="text-button" onClick={reload}>
          Refresh
        </button>
      </div>
      <Feedback error={error} loading={loading} retry={reload} />
      {!loading && !error && (
        <>
          {asVendor && (
            <>
              <h3>Needs your response ({pending.length})</h3>
              {pending.length ? (
                pending.map(render)
              ) : (
                <p>No requests waiting for a response.</p>
              )}
            </>
          )}
          <h3>Upcoming</h3>
          {scheduled.length ? (
            scheduled.map(render)
          ) : (
            <p>No upcoming appointments.</p>
          )}
          <h3>History</h3>
          {history.length ? (
            history.map(render)
          ) : (
            <p>No appointment history.</p>
          )}
        </>
      )}
    </section>
  );
}

export function Reviews({
  vendorId,
  canReport,
}: {
  vendorId: number;
  canReport?: boolean;
}) {
  const { records, error, loading, reload } = useRecords<Review>(
    '/vendors/' + vendorId + '/reviews',
  );
  return (
    <section className="activity-section">
      <h2>Reviews</h2>
      <Feedback error={error} loading={loading} retry={reload} />
      {!loading && !error && !records.length && <p>No reviews yet.</p>}
      {records.map((review) => (
        <article className="activity-entry" key={review.id}>
          <div className="activity-row">
            <strong>{review.service}</strong>
            <span>{review.rating}/5</span>
          </div>
          <p>{review.name}</p>
          {review.comment && <p>{review.comment}</p>}
          {canReport && <ReportForm kind="review" id={review.id} />}
        </article>
      ))}
    </section>
  );
}

export function Notifications() {
  const { records, error, loading, reload } =
    useRecords<Notification>('/my/notifications');
  const action = useAction();
  return (
    <section className="activity-section">
      <div className="activity-row">
        <h2>Notifications</h2>
        <button className="text-button" onClick={reload}>
          Refresh
        </button>
      </div>
      <Feedback error={error} loading={loading} retry={reload} />
      <Feedback error={action.error} />
      {!loading && !error && !records.length && <p>No notifications yet.</p>}
      {records.map((notification) => (
        <article className="activity-entry" key={notification.id}>
          <div className="activity-row">
            <div>
              <p>{notification.message}</p>
              <time dateTime={notification.created_at}>
                {formatTime(notification.created_at)}
              </time>
            </div>
            {!notification.read && (
              <button
                className="text-button"
                disabled={action.busy}
                onClick={() =>
                  action.run(async () => {
                    await request(
                      '/my/notifications/' + notification.id,
                      'PATCH',
                    );
                    reload();
                  })
                }
              >
                Mark as read
              </button>
            )}
          </div>
        </article>
      ))}
    </section>
  );
}
