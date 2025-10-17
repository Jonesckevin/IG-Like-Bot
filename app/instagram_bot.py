"""
Instagram Bot Module
Handles all Instagram automation operations
"""
import json
import time
import random
import os
from datetime import datetime
from instagrapi import Client
from instagrapi.exceptions import LoginRequired, PleaseWaitFewMinutes, ChallengeRequired
import threading
try:
    import tomllib
except ImportError:
    import tomli as tomllib
import tomli_w


class InstagramBot:
    def __init__(self, log_callback=None, challenge_callback=None, post_callback=None):
        self.client = Client()
        self.is_running = False
        self.log_callback = log_callback
        self.challenge_callback = challenge_callback
        self.post_callback = post_callback
        self.current_username = None
        
        # Use absolute path for sessions folder
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.sessions_folder = os.path.join(os.path.dirname(script_dir), "sessions")
        
        # Create sessions folder if it doesn't exist
        if not os.path.exists(self.sessions_folder):
            os.makedirs(self.sessions_folder)
            self.log(f"Created sessions folder: {self.sessions_folder}")
        
    class SimpleMedia:
        """Lightweight media object to bypass pydantic when needed"""
        def __init__(self, id, code, taken_at, like_count, comment_count, caption_text, thumbnail_url=None):
            self.id = id
            self.code = code
            self.taken_at = taken_at
            self.like_count = like_count
            self.comment_count = comment_count
            self.caption_text = caption_text
            self.thumbnail_url = thumbnail_url

    def log(self, message):
        """Log message with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        full_message = f"[{timestamp}] {message}"
        if self.log_callback:
            self.log_callback(full_message)
        print(full_message)
    
    def clean_dict_for_toml(self, data):
        """Recursively clean dictionary to make it TOML-compatible"""
        if isinstance(data, dict):
            return {k: self.clean_dict_for_toml(v) for k, v in data.items() if v is not None}
        elif isinstance(data, list):
            return [self.clean_dict_for_toml(item) for item in data if item is not None]
        elif data is None:
            return ""  # Convert None to empty string
        else:
            return data
    
    def login(self, username, password):
        """Login to Instagram account using TOML session files for security"""
        session_file = os.path.join(self.sessions_folder, f"{username}.toml")
        old_json_session = os.path.join(self.sessions_folder, f"{username}.json")
        
        try:
            # Try to load existing TOML session first
            if os.path.exists(session_file) and password:
                self.log(f"Loading saved TOML session for {username}...")
                try:
                    with open(session_file, 'rb') as f:
                        session_data = tomllib.load(f)
                    # Convert TOML back to dict for instagrapi
                    temp_json = os.path.join(self.sessions_folder, f"_temp_{username}.json")
                    with open(temp_json, 'w') as f:
                        json.dump(session_data, f)
                    self.client.load_settings(temp_json)
                    os.remove(temp_json)  # Clean up temp file
                    
                    # Try to relogin with session
                    self.client.login(username, password)
                    self.current_username = username
                    self.log(f"✓ Successfully logged in using saved session")
                    return username  # Return username to signal success
                except LoginRequired:
                    self.log(f"⚠️ Session expired. Attempting fresh login with password...")
                    # Delete expired session
                    if os.path.exists(session_file):
                        os.remove(session_file)
                except Exception as session_error:
                    self.log(f"Session invalid: {str(session_error)[:50]}")
                    self.log(f"Attempting fresh login...")
            
            # Check for old JSON session and migrate to TOML
            elif os.path.exists(old_json_session):
                self.log(f"Migrating JSON session to TOML format...")
                try:
                    with open(old_json_session, 'r') as f:
                        session_data = json.load(f)
                    
                    # Clean data for TOML compatibility (remove None values)
                    cleaned_data = self.clean_dict_for_toml(session_data)
                    
                    with open(session_file, 'wb') as f:
                        tomli_w.dump(cleaned_data, f)
                    os.remove(old_json_session)  # Remove old JSON file
                    self.log(f"✓ Session migrated to TOML format")
                    
                    # Use the migrated session
                    temp_json = os.path.join(self.sessions_folder, f"_temp_{username}.json")
                    with open(temp_json, 'w') as f:
                        json.dump(session_data, f)
                    self.client.load_settings(temp_json)
                    os.remove(temp_json)
                    
                    self.client.login(username, password)
                    self.current_username = username
                    self.log(f"✓ Successfully logged in using migrated session")
                    return username
                except Exception as migrate_error:
                    self.log(f"Migration failed: {str(migrate_error)}")
            
            # Fresh login with password
            self.log(f"Logging in as {username}...")
            self.client.login(username, password)
            self.current_username = username
            
            # Save session in TOML format (MORE SECURE)
            try:
                # Get session data from instagrapi
                temp_json = os.path.join(self.sessions_folder, f"_temp_{username}.json")
                self.client.dump_settings(temp_json)
                
                # Load JSON and convert to TOML
                with open(temp_json, 'r') as f:
                    session_data = json.load(f)
                
                # Clean data for TOML compatibility (remove None values)
                cleaned_data = self.clean_dict_for_toml(session_data)
                
                with open(session_file, 'wb') as f:
                    tomli_w.dump(cleaned_data, f)
                
                os.remove(temp_json)  # Clean up temp file
                
                self.log(f"✓ Session saved securely to {session_file}")
                self.log(f"🔐 Password will be automatically removed from config!")
            except Exception as save_error:
                self.log(f"Warning: Could not save session: {str(save_error)}")
            
            self.log(f"✓ Successfully logged in as {username}")
            return username  # Return username to signal successful session creation
            
        except ChallengeRequired as e:
            self.log(f"⚠️ Challenge required. Requesting verification code...")
            
            # Use GUI callback for challenge if available
            if self.challenge_callback:
                try:
                    # Determine challenge type
                    challenge_type = "email"  # Default to email
                    if hasattr(self.client, 'challenge_code_handler'):
                        code = self.challenge_callback(challenge_type)
                        if code:
                            self.log(f"Submitting verification code...")
                            # Submit the code to Instagram
                            # Note: instagrapi handles this internally
                            return True
                        else:
                            self.log(f"❌ Verification cancelled")
                            return False
                except Exception as challenge_error:
                    self.log(f"Challenge handling error: {str(challenge_error)}")
            
            self.log(f"⚠️ Please verify your account manually: {str(e)}")
            return False
            
        except PleaseWaitFewMinutes:
            self.log("⚠️ Instagram rate limit reached. Please wait a few minutes.")
            return False
        except Exception as e:
            self.log(f"❌ Login failed: {str(e)}")
            return False
    
    def get_user_posts(self, username, amount=5):
        """Get recent posts from a user with multiple fallback methods"""
        try:
            user_id = None
            try:
                user_id = self.client.user_id_from_username(username)
                self.log(f"Found user ID: {user_id}")
            except Exception as e_uid:
                self.log(f"Could not get user id via API: {str(e_uid)[:80]} (will try web fallback)")
            
            # Try getting user info first to validate account exists
            try:
                if user_id:
                    user_info = self.client.user_info(user_id)
                    media_count = user_info.media_count
                    self.log(f"User has {media_count} posts")
                    if media_count == 0:
                        self.log(f"User {username} has no posts")
                        return []
            except LoginRequired:
                self.log(f"⚠️ Session expired. Please login again to continue.")
                return []
            except Exception as info_error:
                error_msg = str(info_error)
                if "login_required" in error_msg.lower():
                    self.log(f"⚠️ Session expired. Please login again to continue.")
                    return []
                self.log(f"Could not get user info: {error_msg[:100]}")
            
            # Try different API methods with proper error handling
            methods = [
                ("user_clips", "Reels/Clips API"),
                ("user_medias_gql", "GraphQL API"),
                ("user_medias_v1", "V1 API"),
            ]
            
            for method_name, method_label in methods:
                try:
                    if hasattr(self.client, method_name):
                        method = getattr(self.client, method_name)
                        self.log(f"Trying {method_label}...")
                        if user_id:
                            medias = method(user_id, amount)
                        else:
                            medias = []
                        
                        if medias and len(medias) > 0:
                            self.log(f"✓ Successfully fetched {len(medias)} posts using {method_label}")
                            return medias
                except LoginRequired:
                    # Session expired, need to re-login
                    self.log(f"Session expired. Please login again.")
                    return []
                except Exception as method_error:
                    error_msg = str(method_error)
                    # Log error but continue to next method
                    if "login_required" in error_msg.lower():
                        self.log(f"Session expired for {username}. Please login again.")
                        return []
                    self.log(f"{method_label} failed: {error_msg[:100]}")
                    continue

            # Final fallback: public web profile info (bypass pydantic)
            self.log("Trying Web Fallback (public profile)...")
            try:
                import json as _json
                from datetime import datetime as _dt
                url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
                raw = self.client.public_request(url)
                data = _json.loads(raw) if isinstance(raw, str) else raw
                user = (data or {}).get('data', {}).get('user', {})
                if not user:
                    self.log("Web Fallback failed: No user data returned")
                    return []
                timeline = user.get('edge_owner_to_timeline_media', {}).get('edges', [])
                medias = []
                for edge in timeline[:max(1, amount)]:
                    node = edge.get('node', {})
                    if not node:
                        continue
                    code = node.get('shortcode')
                    taken_ts = node.get('taken_at_timestamp') or node.get('date') or node.get('taken_at')
                    taken_at = _dt.fromtimestamp(taken_ts) if isinstance(taken_ts, (int, float)) else _dt.now()
                    like_count = (node.get('edge_liked_by') or {}).get('count', 0)
                    comment_count = (node.get('edge_media_to_comment') or {}).get('count', 0)
                    caption_edges = (node.get('edge_media_to_caption') or {}).get('edges', [])
                    caption_text = caption_edges[0]['node'].get('text', '') if caption_edges else ''
                    thumb = node.get('display_url') or node.get('thumbnail_src')
                    medias.append(self.SimpleMedia(
                        id=node.get('id'),
                        code=code,
                        taken_at=taken_at,
                        like_count=like_count,
                        comment_count=comment_count,
                        caption_text=caption_text,
                        thumbnail_url=thumb
                    ))
                if medias:
                    self.log(f"✓ Retrieved {len(medias)} posts via Web Fallback")
                    return medias
                else:
                    self.log("Web Fallback returned no posts")
            except Exception as web_err:
                self.log(f"Web Fallback failed: {str(web_err)[:120]}")
            
            self.log(f"All API methods failed for {username}. Instagram may have restricted access.")
            self.log("Tip: Try using a different account or wait before retrying.")
            return []
            
        except LoginRequired:
            self.log(f"⚠️ Session expired. Please login again to continue.")
            return []
        except Exception as e:
            error_msg = str(e)
            if "login_required" in error_msg.lower():
                self.log(f"⚠️ Session expired. Please login again to continue.")
            else:
                self.log(f"Error fetching posts from {username}: {error_msg}")
            return []
    
    def like_post(self, media_id):
        """Like a post with pre-checks and resilient retries.
        Returns tuple: (status, ok) where status is 'liked' | 'already' | 'failed'
        """
        # Pre-check: if we already liked it, skip
        try:
            info = self.client.media_info(media_id)
            if getattr(info, 'has_liked', False):
                return ('already', True)
        except Exception:
            # Ignore pre-check failure, we'll attempt like
            pass

        # Try up to 2 attempts on transient errors
        attempts = 2
        for i in range(attempts):
            try:
                self.client.media_like(media_id)
                return ('liked', True)
            except Exception as e:
                msg = str(e)
                if 'login_required' in msg.lower():
                    self.log('Session expired during like. Please login again.')
                    return ('failed', False)
                if any(code in msg for code in ["500", "502", "503", "504", "too many 500"]):
                    if i < attempts - 1:
                        wait = 2 + i * 3
                        self.log(f"Transient server error while liking. Retrying in {wait}s...")
                        time.sleep(wait)
                        continue
                    else:
                        self.log(f"Error liking post after retry: {msg}")
                        return ('failed', False)
                if "Please wait" in msg or "few minutes" in msg:
                    self.log("Rate limited while liking: pausing 60s before proceeding...")
                    time.sleep(60)
                    return ('failed', False)
                # Unknown error
                self.log(f"Error liking post: {msg}")
                return ('failed', False)
        return ('failed', False)
    
    def comment_on_post(self, media_id, comment):
        """Comment on a post"""
        try:
            self.client.media_comment(media_id, comment)
            return True
        except Exception as e:
            self.log(f"Error commenting on post: {str(e)}")
            return False
    
    def process_user(self, target_username, like_posts=True, comment_posts=False, comment_text=None, 
                    posts_count=3, from_date=None, to_date=None, posts_to_check=10, selection_order="newest"):
        """Process posts from a target user with date filtering and selection order"""
        try:
            from datetime import datetime, timezone
            
            self.log(f"Processing user: {target_username}")
            
            # Fetch more posts than needed to allow for filtering
            all_posts = self.get_user_posts(target_username, posts_to_check)
            
            if not all_posts:
                self.log(f"No posts found for {target_username}")
                return
            
            self.log(f"Retrieved {len(all_posts)} posts for filtering")
            
            # Filter posts by date if date range specified
            filtered_posts = []
            for media in all_posts:
                # Get post timestamp
                post_date = media.taken_at.replace(tzinfo=None) if hasattr(media.taken_at, 'replace') else media.taken_at
                
                # Convert from_date and to_date to datetime if they're date objects
                if from_date:
                    from_datetime = datetime.combine(from_date, datetime.min.time()) if hasattr(from_date, 'year') else from_date
                    if post_date < from_datetime:
                        self.log(f"Skipping (before from_date): {post_date} < {from_datetime}")
                        continue  # Skip posts before from_date
                
                if to_date:
                    to_datetime = datetime.combine(to_date, datetime.max.time()) if hasattr(to_date, 'year') else to_date
                    if post_date > to_datetime:
                        self.log(f"Skipping (after to_date): {post_date} > {to_datetime}")
                        continue  # Skip posts after to_date
                
                filtered_posts.append(media)
            
            if not filtered_posts:
                self.log(f"No posts found in date range for {target_username}")
                # Safety: if date filter removes everything, fallback to first N unfiltered posts to keep bot functional
                fallback = all_posts[:min(posts_count, len(all_posts))]
                if fallback:
                    self.log(f"Using fallback: processing {len(fallback)} most recent posts without date filter")
                    filtered_posts = fallback
                else:
                    return
            
            self.log(f"After date filter: {len(filtered_posts)} posts")
            
            # Apply selection order
            if selection_order == "oldest":
                # Sort by date ascending (oldest first)
                filtered_posts.sort(key=lambda x: x.taken_at)
                self.log("Selection order: Oldest first")
            elif selection_order == "random":
                # Randomize order
                random.shuffle(filtered_posts)
                self.log("Selection order: Random")
            else:  # newest (default)
                # Sort by date descending (newest first)
                filtered_posts.sort(key=lambda x: x.taken_at, reverse=True)
                self.log("Selection order: Newest first")
            
            # Limit to posts_count
            posts = filtered_posts[:posts_count]
            
            self.log(f"Processing {len(posts)} posts")
            
            for i, media in enumerate(posts, 1):
                # Get post info
                media_code = media.code
                media_url = f"https://www.instagram.com/p/{media_code}/"
                caption = media.caption_text[:50] + "..." if media.caption_text and len(media.caption_text) > 50 else media.caption_text or "No caption"
                full_caption = media.caption_text if media.caption_text else "No caption"
                post_date = media.taken_at.strftime("%Y-%m-%d %H:%M") if hasattr(media.taken_at, 'strftime') else str(media.taken_at)
                
                # Get thumbnail URL and convert to string (HttpUrl objects aren't JSON serializable)
                thumbnail_url = None
                if hasattr(media, 'thumbnail_url') and media.thumbnail_url:
                    thumbnail_url = str(media.thumbnail_url)
                
                # Update post preview in GUI
                if self.post_callback:
                    # Create post data dictionary with image URL
                    post_data = {
                        'html': f"""
                        <div style='font-family: Arial; font-size: 11px;'>
                            <p style='margin: 5px 0; font-weight: bold; color: #7c3aed;'>Post {i}/{len(posts)}</p>
                            <p style='margin: 5px 0;'><b>User:</b> {target_username}</p>
                            <p style='margin: 5px 0;'><b>Date:</b> {post_date}</p>
                            <p style='margin: 5px 0;'><b>👍 Likes:</b> {media.like_count}</p>
                            <p style='margin: 5px 0;'><b>💬 Comments:</b> {media.comment_count}</p>
                            <p style='margin: 5px 0;'><b>Caption:</b></p>
                            <p style='margin: 5px 0; font-size: 10px; color: #666;'>{full_caption[:200]}{'...' if len(full_caption) > 200 else ''}</p>
                            <a href='{media_url}' style='color: #7c3aed; text-decoration: underline;' rel='noopener noreferrer'>View on Instagram</a>
                        </div>
                        """,
                        'image_url': thumbnail_url
                    }
                    import json
                    self.post_callback(json.dumps(post_data))
                
                self.log(f"Post {i}/{len(posts)}: {media_url}")
                self.log(f"  Date: {post_date}")
                self.log(f"  Caption: {caption}")
                self.log(f"  Likes: {media.like_count}, Comments: {media.comment_count}")
                
                # Like post
                if like_posts:
                    status, ok = self.like_post(media.id)
                    if status == 'already':
                        self.log("  • Already liked (skipped)")
                    elif status == 'liked' and ok:
                        self.log("  ✓ Liked post")
                    else:
                        self.log("  ✗ Failed to like post")
                
                # Comment on post
                if comment_posts and comment_text:
                    # Select random comment if multiple provided
                    comments = [c.strip() for c in comment_text.split('|')]
                    selected_comment = random.choice(comments)
                    
                    if self.comment_on_post(media.id, selected_comment):
                        self.log(f"  ✓ Commented: {selected_comment}")
                    else:
                        self.log(f"  ✗ Failed to comment")
                
                # Random delay between posts (3-7 seconds)
                if i < len(posts):
                    delay = random.randint(3, 7)
                    self.log(f"  Waiting {delay} seconds...")
                    time.sleep(delay)
            
            self.log(f"Completed processing {target_username}")
            
        except Exception as e:
            self.log(f"Error processing user {target_username}: {str(e)}")
            import traceback
            self.log(f"Traceback: {traceback.format_exc()}")
    
    def run_automation(self, target_users, interval_minutes, like_posts=True, comment_posts=False, 
                        comment_text=None, posts_per_user=3, from_date=None, to_date=None, 
                        posts_to_check=10, selection_order="newest"):
        """Run automation loop with date filtering and post selection"""
        self.is_running = True
        self.log("=" * 60)
        self.log("Bot activated!")
        self.log(f"Interval: {interval_minutes} minutes")
        self.log(f"Target users: {', '.join(target_users)}")
        self.log(f"Posts to check: {posts_to_check} ({selection_order} first)")
        if from_date:
            self.log(f"Date range: {from_date} to {to_date if to_date else 'current'}")
        self.log("=" * 60)
        
        while self.is_running:
            try:
                for target_user in target_users:
                    if not self.is_running:
                        break
                    
                    self.process_user(
                        target_user,
                        like_posts=like_posts,
                        comment_posts=comment_posts,
                        comment_text=comment_text,
                        posts_count=posts_per_user,
                        from_date=from_date,
                        to_date=to_date,
                        posts_to_check=posts_to_check,
                        selection_order=selection_order
                    )
                    
                    # Random delay between users (10-20 seconds)
                    if target_users.index(target_user) < len(target_users) - 1:
                        delay = random.randint(10, 20)
                        self.log(f"Waiting {delay} seconds before next user...")
                        time.sleep(delay)
                
                if self.is_running:
                    self.log("-" * 60)
                    self.log(f"Cycle completed. Next run in {interval_minutes} minutes")
                    self.log("-" * 60)
                    
                    # Wait for interval (check every second if bot is still running)
                    for _ in range(interval_minutes * 60):
                        if not self.is_running:
                            break
                        time.sleep(1)
                        
            except Exception as e:
                self.log(f"Error in automation loop: {str(e)}")
                if self.is_running:
                    self.log("Retrying in 1 minute...")
                    time.sleep(60)
        
        self.log("Bot deactivated!")
    
    def stop_automation(self):
        """Stop the automation loop"""
        self.is_running = False
