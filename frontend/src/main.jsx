import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
function App() {
  const [token,setToken]=useState(localStorage.getItem("token")||"");
  const [user,setUser]=useState(JSON.parse(localStorage.getItem("user")||"null"));
  const [events,setEvents]=useState([]);
  const [bookings,setBookings]=useState([]);
  const [tab,setTab]=useState("events");
  const [error,setError]=useState("");
  const [message,setMessage]=useState("");
  const [authMode,setAuthMode]=useState("login");
  const [form,setForm]=useState({name:"",email:"",password:""});
  const [search,setSearch]=useState("");
  const [quantities,setQuantities]=useState({});
  const [newEvent,setNewEvent]=useState({code:"",name:"",venue:"",category:"concert",starts_at:"",ticket_price:"",seats_available:""});
  const headers=()=>({"Content-Type":"application/json",...(token?{Authorization:"Bearer "+token}:{})});
  async function request(path,options={}) {
    const response=await fetch(API+path,{...options,headers:{...headers(),...(options.headers||{})}});
    const data=response.status===204?null:await response.json().catch(()=>({}));
    if(!response.ok) throw new Error(data?.detail||"Request failed");
    return data;
  }
  async function loadEvents(){try{setEvents(await request("/api/events"));}catch(e){setError(e.message);}}
  async function loadBookings(){try{setBookings(await request("/api/bookings/me"));}catch(e){setError(e.message);}}
  useEffect(()=>{loadEvents();},[]);
  useEffect(()=>{if(token){loadEvents();loadBookings();}},[token]);
  async function authenticate(e){
    e.preventDefault();setError("");setMessage("");
    try{
      const path=authMode==="login"?"/api/auth/login":"/api/auth/register";
      const result=await request(path,{method:"POST",body:JSON.stringify(form)});
      if(authMode==="login"){setToken(result.access_token);setUser(result.user);localStorage.setItem("token",result.access_token);localStorage.setItem("user",JSON.stringify(result.user));}
      else {setAuthMode("login");setMessage("Account created. Please log in.");}
    }catch(e){setError(e.message);}
  }
  async function book(id){try{await request(`/api/events/${id}/book`,{method:"POST",body:JSON.stringify({tickets:Number(quantities[id]||1)})});setMessage("Tickets booked successfully.");loadEvents();loadBookings();}catch(e){setError(e.message);}}
  async function cancel(id){try{await request(`/api/bookings/${id}/cancel`,{method:"POST"});setMessage("Booking cancelled and seats restored.");loadEvents();loadBookings();}catch(e){setError(e.message);}}
  async function createEvent(e){e.preventDefault();try{await request("/api/events",{method:"POST",body:JSON.stringify({...newEvent,ticket_price:Number(newEvent.ticket_price),seats_available:Number(newEvent.seats_available),starts_at:new Date(newEvent.starts_at).toISOString()})});setMessage("Event published.");setNewEvent({code:"",name:"",venue:"",category:"concert",starts_at:"",ticket_price:"",seats_available:""});loadEvents();}catch(e){setError(e.message);}}
  async function addSeats(id){const seats=Number(window.prompt("How many seats should be added?","10"));if(!Number.isInteger(seats)||seats<1)return;try{await request(`/api/events/${id}/add-seats`,{method:"POST",body:JSON.stringify({seats})});setMessage("Seats added.");loadEvents();}catch(e){setError(e.message);}}
  async function deleteEvent(id){if(!window.confirm("Delete this event? Events with confirmed bookings cannot be deleted."))return;try{await request(`/api/events/${id}`,{method:"DELETE"});setMessage("Event deleted.");loadEvents();}catch(e){setError(e.message);}}
  async function renameEvent(event){const name=window.prompt("Update event name:",event.name);if(!name||name===event.name)return;try{await request(`/api/events/${event.id}`,{method:"PUT",body:JSON.stringify({...event,name})});setMessage("Event updated.");loadEvents();}catch(e){setError(e.message);}}
  function logout(){localStorage.removeItem("token");localStorage.removeItem("user");setToken("");setUser(null);setTab("events");}
  const visible=events.filter(e=>(e.name+" "+e.venue+" "+e.category).toLowerCase().includes(search.toLowerCase()));
  if(!token)return <main className="auth-wrap"><section className="auth-card"><div className="brand-mark">E</div><p className="eyebrow">YOUR NEXT EXPERIENCE STARTS HERE</p><h1>{authMode==="login"?"Welcome back":"Create your account"}</h1><p className="muted">Discover events. Book your place. Make memories.</p><form onSubmit={authenticate} className="stack">{authMode==="register"&&<input placeholder="Full name" required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/>}<input type="email" placeholder="Email address" required value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/><input type="password" placeholder="Password (8+ characters)" minLength="8" required value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/><button className="primary">{authMode==="login"?"Sign in":"Create account"}</button></form><p className="switch">{authMode==="login"?"New to Evently?":"Already registered?"} <button onClick={()=>setAuthMode(authMode==="login"?"register":"login")}>{authMode==="login"?"Create an account":"Sign in"}</button></p>{error&&<p className="error">{error}</p>}{message&&<p className="success">{message}</p>}</section></main>;
  return <div className="app-shell"><header className="topbar"><a className="brand" href="#"><span className="brand-mark small">E</span> evently</a><nav><button className={tab==="events"?"active":""} onClick={()=>setTab("events")}>Explore events</button><button className={tab==="bookings"?"active":""} onClick={()=>setTab("bookings")}>My bookings</button>{user?.role==="admin"&&<button className={tab==="admin"?"active":""} onClick={()=>setTab("admin")}>Manage events</button>}</nav><div className="profile"><span>{user?.name||user?.email}</span><button className="logout" onClick={logout}>Log out</button></div></header>
  <main className="content"><section className="hero"><div><p className="eyebrow">MAKE TIME FOR WHAT MOVES YOU</p><h1>Find your next<br/><em>unforgettable</em> moment.</h1><p>From live music to big ideas — find events worth showing up for.</p></div><div className="hero-art"><div className="orb orb-one"></div><div className="orb orb-two"></div><div className="hero-ticket">ADMIT ONE<br/><b>YOUR NIGHT<br/>STARTS HERE</b><span>✦ ✦ ✦</span></div></div></section>
  {error&&<div className="notice error">{error}<button onClick={()=>setError("")}>×</button></div>}{message&&<div className="notice success">{message}<button onClick={()=>setMessage("")}>×</button></div>}
  {tab==="events"&&<><div className="section-head"><div><p className="eyebrow">CURATED FOR YOU</p><h2>Upcoming events</h2></div><input className="search" placeholder="Search events, venues, categories..." value={search} onChange={e=>setSearch(e.target.value)}/></div><div className="event-grid">{visible.map((event,i)=><article className="event-card" key={event.id}><div className={"event-cover cover-"+(i%4)}><span>{event.category}</span><strong>{event.name.split(" ").slice(0,2).join(" ")}</strong><small>{new Date(event.starts_at).toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"})}</small></div><div className="event-info"><div><h3>{event.name}</h3><p>⌖ {event.venue}</p><p>{new Date(event.starts_at).toLocaleString()}</p></div><div className="event-bottom"><b>₹{Number(event.ticket_price).toFixed(2)}</b><span>{event.seats_available} seats left</span></div><div className="book-row"><input type="number" min="1" max={event.seats_available} value={quantities[event.id]||1} onChange={e=>setQuantities({...quantities,[event.id]:e.target.value})}/><button disabled={!event.seats_available||new Date(event.starts_at)<=new Date()} onClick={()=>book(event.id)}>Book tickets</button></div></div></article>)}</div>{!visible.length&&<p className="empty">No upcoming events found. Try another search.</p>}</>}
  {tab==="bookings"&&<><div className="section-head"><div><p className="eyebrow">YOUR PLANS</p><h2>My bookings</h2></div></div><div className="booking-list">{bookings.map(b=><article className="booking-card" key={b.id}><div><span className={"status "+b.status}>{b.status}</span><h3>Booking #{b.id}</h3><p>{b.tickets} ticket(s) · Total ₹{Number(b.total_price).toFixed(2)}</p><small>Booked {new Date(b.booked_at).toLocaleString()}</small></div>{b.status==="confirmed"&&<button className="cancel" onClick={()=>cancel(b.id)}>Cancel booking</button>}</article>)}{!bookings.length&&<p className="empty">You have no bookings yet. Explore events to get started.</p>}</div></>}
  {tab==="admin"&&user?.role==="admin"&&<><div className="section-head"><div><p className="eyebrow">ADMIN WORKSPACE</p><h2>Create an event</h2></div></div><form className="admin-form" onSubmit={createEvent}>{Object.keys(newEvent).map(k=><label key={k}>{k.replaceAll("_"," ")}<input required type={k==="starts_at"?"datetime-local":k==="ticket_price"||k==="seats_available"?"number":"text"} min={k==="ticket_price"||k==="seats_available"?"0":undefined} step={k==="ticket_price"?"0.01":undefined} value={newEvent[k]} onChange={e=>setNewEvent({...newEvent,[k]:e.target.value})}/></label>)}<button className="primary">Publish event</button></form><div className="booking-list admin-events">{events.map(event=><article className="booking-card" key={event.id}><div><h3>{event.name}</h3><p>{event.code} · {event.seats_available} seats · {event.venue}</p></div><div className="admin-actions"><button onClick={()=>renameEvent(event)}>Edit name</button><button onClick={()=>addSeats(event.id)}>Add seats</button><button className="cancel" onClick={()=>deleteEvent(event.id)}>Delete</button></div></article>)}</div></>}
  </main><footer>EVENTLY · GOOD EVENTS. GREAT STORIES.</footer></div>;
}
createRoot(document.getElementById("root")).render(<App/>);
