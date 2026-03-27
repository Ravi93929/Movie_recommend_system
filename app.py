import os
import pickle
import requests
import pandas as pd
import streamlit as st
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(
    page_title="Netflix Style Movie Recommender",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed"
)

TMDB_API_KEY = st.secrets.get("TMDB_API_KEY", os.getenv("TMDB_API_KEY", "")).strip()

INVALID_KEYS = {
    "",
    "your api key",
    "your_api_key",
    "paste_your_api_key_here",
}

POSTER_FALLBACK = "https://via.placeholder.com/500x750?text=Poster+Unavailable"


@st.cache_resource
def load_data():
    with open("movie_data.pkl", "rb") as file:
        movies, cosine_sim = pickle.load(file)
    return movies, cosine_sim


movies, cosine_sim = load_data()

if "recommended" not in st.session_state:
    st.session_state.recommended = False


def get_recommendations(title, cosine_sim_matrix=cosine_sim):
    matched = movies[movies["title"] == title]

    if matched.empty:
        return pd.DataFrame()

    idx = matched.index[0]
    sim_scores = list(enumerate(cosine_sim_matrix[idx]))
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)[1:11]

    movie_indices = [i[0] for i in sim_scores]
    similarity_scores = [round(float(i[1]) * 100, 2) for i in sim_scores]

    recommended = movies[["title", "movie_id"]].iloc[movie_indices].copy()
    recommended["similarity"] = similarity_scores
    return recommended


@st.cache_data(show_spinner=False)
def fetch_movie_details(movie_id):
    if TMDB_API_KEY.lower() in INVALID_KEYS:
        return {
            "movie_id": movie_id,
            "poster_url": POSTER_FALLBACK,
            "overview": "TMDB API key not set.",
            "rating": "N/A",
            "release_date": "N/A"
        }

    url = f"https://api.themoviedb.org/3/movie/{movie_id}?api_key={TMDB_API_KEY}"

    try:
        response = requests.get(url, timeout=4)
        response.raise_for_status()
        data = response.json()

        poster_path = data.get("poster_path")
        overview = data.get("overview") or "No overview available."
        rating = data.get("vote_average", "N/A")
        release_date = data.get("release_date", "N/A")

        poster_url = (
            f"https://image.tmdb.org/t/p/w500{poster_path}"
            if poster_path else POSTER_FALLBACK
        )

        return {
            "movie_id": movie_id,
            "poster_url": poster_url,
            "overview": overview,
            "rating": rating,
            "release_date": release_date
        }

    except requests.exceptions.RequestException:
        return {
            "movie_id": movie_id,
            "poster_url": POSTER_FALLBACK,
            "overview": "Could not fetch movie details.",
            "rating": "N/A",
            "release_date": "N/A"
        }


def fetch_all_movie_details(movie_ids):
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(fetch_movie_details, movie_ids))
    return {item["movie_id"]: item for item in results}


@st.cache_data(show_spinner=False)
def get_featured_movies():
    available = movies[["title", "movie_id"]].dropna().drop_duplicates()
    sample_size = min(10, len(available))
    return available.sample(sample_size, random_state=42).reset_index(drop=True)


def render_movie_grid(dataframe, details_map, show_similarity=False):
    for i in range(0, len(dataframe), 5):
        cols = st.columns(5)

        for col, (_, row) in zip(cols, dataframe.iloc[i:i+5].iterrows()):
            details = details_map.get(row["movie_id"], {
                "poster_url": POSTER_FALLBACK,
                "overview": "No details available.",
                "rating": "N/A",
                "release_date": "N/A"
            })

            title = str(row["title"])
            if len(title) > 30:
                title = title[:30] + "..."

            overview = details["overview"]
            if len(overview) > 80:
                overview = overview[:80] + "..."

            with col:
                st.image(details["poster_url"], use_container_width=True)

                st.markdown(f"""
                <div style="height:50px; font-weight:600; font-size:14px;">
                    {title}
                </div>
                """, unsafe_allow_html=True)

                if show_similarity:
                    st.markdown(f"""
                    <div style="height:20px; color:gray; font-size:13px;">
                        Match: {row['similarity']}%
                    </div>
                    """, unsafe_allow_html=True)

                st.markdown(f"""
                <div style="height:40px; font-size:13px; color:#ccc;">
                    ⭐ {details['rating']} <br>
                    📅 {details['release_date']}
                </div>
                """, unsafe_allow_html=True)

                st.markdown(f"""
                <div style="height:70px; font-size:12px; color:#aaa;">
                    {overview}
                </div>
                """, unsafe_allow_html=True)


st.markdown("""
<style>
    html, body, [class*="css"] {
        font-family: Arial, sans-serif;
    }

    .stApp {
        background-color: #141414;
        color: white;
    }

    .block-container {
        padding-top: 0rem;
        padding-left: 2rem;
        padding-right: 2rem;
        padding-bottom: 2rem;
        max-width: 1500px;
    }

    header, footer {
        visibility: hidden;
    }

    .topbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 18px 0 10px 0;
    }

    .brand {
        font-size: 34px;
        font-weight: 800;
        color: #E50914;
        letter-spacing: 1px;
    }

    .brand-sub {
        font-size: 14px;
        color: #b3b3b3;
        margin-top: -4px;
    }

    .hero {
        position: relative;
        min-height: 320px;
        border-radius: 18px;
        overflow: hidden;
        margin: 10px 0 24px 0;
        border: 1px solid rgba(255,255,255,0.06);
    }

    .hero::before {
        content: "";
        position: absolute;
        inset: 0;
        background-size: cover;
        background-position: center;
        animation: heroSlider 18s infinite;
        z-index: 0;
    }

    .hero::after {
        content: "";
        position: absolute;
        inset: 0;
        background: linear-gradient(
            to right,
            rgba(0,0,0,0.90) 25%,
            rgba(0,0,0,0.55) 55%,
            rgba(0,0,0,0.18) 100%
        );
        z-index: 1;
    }

    @keyframes heroSlider {
        0% {
            background-image: url("https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?auto=format&fit=crop&w=1600&q=80");
        }
        33% {
            background-image: url("https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?auto=format&fit=crop&w=1600&q=80");
        }
        66% {
            background-image: url("https://images.unsplash.com/photo-1478720568477-152d9b164e26?auto=format&fit=crop&w=1600&q=80");
        }
        100% {
            background-image: url("https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?auto=format&fit=crop&w=1600&q=80");
        }
    }

    .hero-content {
        position: relative;
        z-index: 2;
        padding: 40px 36px;
        max-width: 650px;
    }

    .hero-title {
        font-size: 52px;
        font-weight: 800;
        line-height: 1.05;
        margin-bottom: 14px;
        color: white;
    }

    .hero-desc {
        font-size: 17px;
        color: #d6d6d6;
        line-height: 1.6;
        margin-bottom: 18px;
    }

    .hero-badge {
        display: inline-block;
        background-color: rgba(229, 9, 20, 0.18);
        color: #ffb3b3;
        border: 1px solid rgba(229, 9, 20, 0.35);
        padding: 8px 14px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 700;
        margin-right: 10px;
    }

    .section-heading {
        font-size: 24px;
        font-weight: 700;
        color: white;
        margin: 18px 0 12px 0;
    }

    .divider-space {
        height: 8px;
    }

    div[data-testid="stTextInput"] input {
        background-color: #1f1f1f !important;
        color: white !important;
        border: 1px solid #333 !important;
        border-radius: 10px !important;
    }

    div[data-testid="stSelectbox"] > div {
        background-color: #1f1f1f;
        border-radius: 10px;
    }

    div[data-testid="stButton"] button {
        background-color: #E50914;
        color: white;
        font-weight: 700;
        border: none;
        border-radius: 10px;
        width: 100%;
        height: 3rem;
    }

    div[data-testid="stButton"] button:hover {
        background-color: #b20710;
        color: white;
    }

    .footer-note {
        text-align: center;
        color: #8c8c8c;
        font-size: 13px;
        margin-top: 18px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="topbar">
    <div>
        <div class="brand">The Guru</div>
        <div class="brand-sub">Movie Recommendation Experience</div>
    </div>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <div class="hero-content">
        <div class="hero-title">Unlimited movie matches, smarter recommendations.</div>
        <div class="hero-desc">
            Pick a movie you like and discover similar titles using a content-based recommendation engine powered by similarity analysis.
        </div>
        <span class="hero-badge">Top 10 Recommendations</span>
        <span class="hero-badge">TMDB Posters</span>
        <span class="hero-badge">Fast Search</span>
    </div>
</div>
""", unsafe_allow_html=True)

if TMDB_API_KEY.lower() in INVALID_KEYS:
    st.warning("TMDB API key not set. Recommendations will work, but posters and extra movie details may not load.")

movie_list = sorted(movies["title"].dropna().unique())

left, middle, right = st.columns([2.2, 1.8, 1])

with left:
    search_query = st.text_input("Search movie", placeholder="Type a movie name...")

filtered_movies = [
    movie for movie in movie_list
    if search_query.lower() in movie.lower()
] if search_query else movie_list

if not filtered_movies:
    filtered_movies = movie_list[:50]

with middle:
    selected_movie = st.selectbox("Choose movie", filtered_movies)

with right:
    st.markdown("<div class='divider-space'></div>", unsafe_allow_html=True)
    button_label = "Recommend" if not st.session_state.recommended else "⬅ Back"
    clicked = st.button(button_label)

if clicked:
    st.session_state.recommended = not st.session_state.recommended

if not st.session_state.recommended:
    st.markdown("<div class='section-heading'>Popular on the Platform</div>", unsafe_allow_html=True)

    featured_movies = get_featured_movies()
    featured_ids = featured_movies["movie_id"].tolist()
    featured_details = fetch_all_movie_details(featured_ids)

    render_movie_grid(featured_movies, featured_details, show_similarity=False)

if st.session_state.recommended:
    with st.spinner("Loading movie recommendations..."):
        recommendations = get_recommendations(selected_movie)

        if recommendations.empty:
            st.error("Movie not found in database.")
        else:
            movie_ids = recommendations["movie_id"].tolist()
            details_map = fetch_all_movie_details(movie_ids)

            st.markdown(
                f"<div class='section-heading'>Because you watched: {selected_movie}</div>",
                unsafe_allow_html=True
            )
            render_movie_grid(recommendations, details_map, show_similarity=True)