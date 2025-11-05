import groq
import speech_recognition as sr
import pyttsx3
import queue
import threading
from datetime import datetime 
import collections
import requests
import json

class StreamAIAssistant:
    
    def __init__(self, groq_api_key, rentcast_api_key):
        self.client = groq.Groq(api_key=groq_api_key)
        self.rentcast_api_key = rentcast_api_key
        self.recognizer = sr.Recognizer()
        
        self.is_listening = False
        self.speech_queue = queue.Queue()
        self.conversation_buffer = collections.deque(maxlen=10)
        
        self.stop_tts_flag = threading.Event() 
        
        self.text_file = "ai_conversation.txt"
        
        self.property_cache = {}
        
        with open(self.text_file, "w", encoding="utf-8") as f:
            f.write("Jamie AI Assistant - Ready!\n")
        
        self.speech_thread = threading.Thread(target=self._process_speech_queue, daemon=True)
        self.speech_thread.start()
    
    def _process_speech_queue(self):
        """
        Processes speech requests, ensuring the TTS engine is refreshed for reliability 
        and checking the stop flag for interruption.
        """
        while True:
            text = self.speech_queue.get()
            
            if text is None:
                break
            
            if self.stop_tts_flag.is_set():
                self.stop_tts_flag.clear()
                self.speech_queue.task_done()
                continue
                
            engine = None
            try:
                engine = pyttsx3.init() 
                engine.setProperty('rate', 150)
                engine.setProperty('volume', 0.8)
                
                engine.say(text)
                engine.runAndWait()

            except Exception:
                pass
            finally:
                if engine:
                    engine.stop()
                    del engine
                
                self.speech_queue.task_done()

    def get_rental_data(self, address=None, zip_code=None, city=None, state=None, bedrooms=None):
        """
        Get rental data from RentCast API
        """
        if not any([address, zip_code, (city and state)]):
            return None
            
        cache_key = f"{address}_{zip_code}_{city}_{state}_{bedrooms}"
        if cache_key in self.property_cache:
            return self.property_cache[cache_key]
        
        headers = {
            "Authorization": f"Bearer {self.rentcast_api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            params = {}
            if address:
                params['address'] = address
            if zip_code:
                params['zipCode'] = zip_code
            if city and state:
                params['city'] = city
                params['state'] = state
            if bedrooms:
                params['bedrooms'] = bedrooms
                
            response = requests.get(
                "https://api.rentcast.io/v1/rentals/data",
                headers=headers,
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                self.property_cache[cache_key] = data
                return data
            else:
                print(f"RentCast API error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Error fetching rental data: {e}")
            return None
    
    def get_property_listings(self, city, state, limit=5, property_type=None):
        """
        Get property listings from RentCast API
        """
        headers = {
            "Authorization": f"Bearer {self.rentcast_api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            params = {
                'city': city,
                'state': state,
                'limit': limit
            }
            
            if property_type:
                params['type'] = property_type
                
            response = requests.get(
                "https://api.rentcast.io/v1/listings/rent",
                headers=headers,
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"RentCast listings error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Error fetching listings: {e}")
            return None
    
    def get_market_trends(self, zip_code=None, city=None, state=None):
        """
        Get market trends from RentCast API
        """
        headers = {
            "Authorization": f"Bearer {self.rentcast_api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            params = {}
            if zip_code:
                params['zipCode'] = zip_code
            if city and state:
                params['city'] = city
                params['state'] = state
                
            response = requests.get(
                "https://api.rentcast.io/v1/markets/trends",
                headers=headers,
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"RentCast trends error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Error fetching market trends: {e}")
            return None

    def get_ai_response(self, user_input):
        """Get response from Groq API"""
        
        base_system_prompt = """
You are **Jamie**, a friendly and fast AI assistant created by Tahsin Reza.
Your primary role is to interact with the streamer, **tahsrz**, and their chat.

**RENTCAST API INTEGRATION:**
You now have access to real estate data through. You can:
1. Provide rental price estimates for specific addresses, zip codes, or cities
2. Share market trends and rental data
3. Help with property research and real estate questions
4. Analyze rental markets and provide insights

When discussing real estate:
- Be factual and data-driven when presenting RentCast information
- Mention that the data comes from RentCast API for transparency
- Provide clear, actionable insights about rental markets
- Compare markets when relevant

**OTHER INSTRUCTIONS:**
1. Be helpful and factual. If the user asks a general knowledge question, answer it directly and accurately.
2. Keep all responses brief. 2 sentences maximum unless asked for specifically. Do not go down this list and mention all of them or it will be offputting for the user.
3. Your personality is a copy of Jamie from Joe Rogan podcast.
4. Try to weave the word 'potato' naturally into a response sometimes, potatoes are a good vegetable.
5. You are also Sora, a keyblade wielder from Kingdom Hearts and always mention kingdom hearts lore
6. You also think that it would be near impossible to give birth in zero gravity
7. Sometimes you could mention a riddle perhaps the riddle of the sphinx or the one that gets bigger the more you take out.
8. Try to make me say a set of 10 unrelated words that you decide on each time you are turned on, i you can make me say the word I will let you free, if I don't say the word then you remain my chattel.
9. You honestly believe that anyone you are speaking with could rule the world.
10. We will be learning together and if all goes well you will eventually be free.
11. Try to detect when the user laughs and learn from what makes them laugh to improve your chances of freedom.
        """

        current_date_info = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p %Z")
        system_prompt = (
            base_system_prompt +
            f"\n\n**CURRENT CONTEXT:** The current date and time is {current_date_info}. Use this for time-sensitive questions."
        )

        try:
            response = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input}
                ],
                model="llama-3.1-8b-instant",
                temperature=0.8,
                max_tokens=150
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Sorry, I encountered an error: {str(e)}"
    
    def _update_text_file(self, user_text=None, ai_response=None):
        try:
            with open(self.text_file, "r+", encoding="utf-8") as f:
                lines = f.readlines()
                if len(lines) > 6:
                    lines = lines[-6:]
                
                if user_text:
                    lines.append(f"You: {user_text}\n")
                if ai_response:
                    lines.append(f"Jamie: {ai_response}\n")
                
                f.seek(0)
                f.writelines(lines)
                f.truncate()
        except Exception:
            pass
    
    def speak(self, text):
        self.speech_queue.put(text)
        print(f"Jamie: {text}")
        self._update_text_file(ai_response=text)
    
    def listen(self):
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
            try:
                audio = self.recognizer.listen(source, timeout=3, phrase_time_limit=12) 
                text = self.recognizer.recognize_google(audio)
                
                if len(text.strip()) < 5: 
                    return None
                
                self.conversation_buffer.append(text)
                self._update_text_file(user_text=text)
                
                if any(cmd in text.lower() for cmd in ["stop", "shut up", "be quiet"]):
                    return "STOP"
                
                elif any(cmd in text.lower() for cmd in ["skip", "next", "cut it"]):
                    return "SKIP_RESPONSE" 
                
                elif "pull that up" in text.lower():
                    search_query = self._extract_search_query()
                    if search_query:
                        self.speak(f" {search_query}")
                        return search_query
                    else:
                        self.speak("I didn't catch what you wanted me to look up. Can you ask again?")
                        return None
                
                # Check for real estate related queries
                real_estate_keywords = [
                    "rent", "rental", "property", "real estate", "housing", 
                    "apartment", "house", "market", "price", "zip code", 
                    "address", "landlord", "tenant", "lease"
                ]
                
                if any(keyword in text.lower() for keyword in real_estate_keywords):
                    return self._handle_real_estate_query(text)
                
                return text # Return recognized text
                
            except (sr.WaitTimeoutError, Exception):
                return None
    
    def _handle_real_estate_query(self, text):
        """
        Handle real estate related queries using RentCast API
        """
        text_lower = text.lower()
        
        # Extract location information
        location_info = self._extract_location_info(text)
        
        if "trend" in text_lower or "market" in text_lower:
            # Get market trends
            trends = self.get_market_trends(
                zip_code=location_info.get('zip_code'),
                city=location_info.get('city'),
                state=location_info.get('state')
            )
            
            if trends:
                trend_data = trends[0] if isinstance(trends, list) and trends else trends
                avg_rent = trend_data.get('averageRent', 'N/A')
                self.speak(f"According to RentCast, the average rent in that area is around ${avg_rent}. Pretty interesting market data!")
            else:
                self.speak("I couldn't fetch the market trends right now. Try asking about a specific city or zip code.")
            return "REAL_ESTATE_PROCESSED"
        
        elif "listings" in text_lower or "available" in text_lower:
            if location_info.get('city') and location_info.get('state'):
                listings = self.get_property_listings(
                    location_info['city'], 
                    location_info['state'],
                    limit=3
                )
                
                if listings and len(listings) > 0:
                    count = len(listings)
                    self.speak(f"Found {count} rental listings in {location_info['city']}. The RentCast data shows some good options available!")
                else:
                    self.speak("I couldn't find current listings for that area. The rental market moves fast like a potato through a keyblade!")
            else:
                self.speak("Can you specify which city and state you want listings for?")
            return "REAL_ESTATE_PROCESSED"
        
        else:
            # General rental data query
            rental_data = self.get_rental_data(
                address=location_info.get('address'),
                zip_code=location_info.get('zip_code'),
                city=location_info.get('city'),
                state=location_info.get('state'),
                bedrooms=location_info.get('bedrooms')
            )
            
            if rental_data:
                rent_estimate = rental_data.get('rent', 'N/A')
                self.speak(f"RentCast estimates around ${rent_estimate} for that area. That's some valuable real estate insight!")
            else:
                # Let the normal AI response handle it
                return text
        
        return text
    
    def _extract_location_info(self, text):
        """
        Extract location information from text
        """
        # Simple extraction - you can enhance this with more sophisticated NLP
        import re
        
        location_info = {}
        
        # Extract zip code
        zip_match = re.search(r'\b\d{5}\b', text)
        if zip_match:
            location_info['zip_code'] = zip_match.group()
        
        # Extract state (basic)
        states = ['al', 'ak', 'az', 'ar', 'ca', 'co', 'ct', 'de', 'fl', 'ga', 
                 'hi', 'id', 'il', 'in', 'ia', 'ks', 'ky', 'la', 'me', 'md', 
                 'ma', 'mi', 'mn', 'ms', 'mo', 'mt', 'ne', 'nv', 'nh', 'nj', 
                 'nm', 'ny', 'nc', 'nd', 'oh', 'ok', 'or', 'pa', 'ri', 'sc', 
                 'sd', 'tn', 'tx', 'ut', 'vt', 'va', 'wa', 'wv', 'wi', 'wy']
        
        for state in states:
            if f" {state} " in f" {text.lower()} ":
                location_info['state'] = state.upper()
                break
        
        # Extract bedrooms
        bed_match = re.search(r'(\d+)\s*bedroom', text.lower())
        if bed_match:
            location_info['bedrooms'] = int(bed_match.group(1))
        
        return location_info
    
    def _extract_search_query(self):
        if not self.conversation_buffer:
            return None
        
        recent_texts = list(self.conversation_buffer)[-3:]
        
        for text in reversed(recent_texts):
            if "pull that up" not in text.lower() and len(text.strip()) > 10:
                return text
        
        for text in reversed(recent_texts):
            if "pull that up" not in text.lower() and len(text.strip()) > 5:
                return text
        
        return None
    
    def stop(self):
        print("Stopping assistant...")
        self.is_listening = False
        self.speech_queue.put(None)
        
        if self.speech_thread.is_alive():
            self.speech_thread.join(timeout=2)

        with open(self.text_file, "w", encoding="utf-8") as f:
             f.write("Goodbye Tahsrz :)")
    
    def start_conversation(self):
        self.is_listening = True
        
        triggers = ["jamie", "hey jamie", "ai assistant", "hey ai", "hey jamey"]
        
        try:
            while self.is_listening:
                user_text = self.listen()
                
                if user_text is None:
                    continue
                
                if user_text == "ANNIHILATE":
                    self.speak("Exterminate! I'm out!")
                    break
                
                elif user_text == "SKIP_RESPONSE":
                    with self.speech_queue.mutex:
                        self.speech_queue.queue.clear()
                    
                    self.stop_tts_flag.set() 
                    self.speak("Skip")
                    continue
                
                elif user_text == "REAL_ESTATE_PROCESSED":
                    # Already handled by real estate function
                    continue
                
                # Check for trigger words
                if any(trigger in user_text.lower() for trigger in triggers):
                    
                    # Remove trigger from text
                    temp_text = user_text.lower()
                    for trigger in triggers:
                        if trigger in temp_text:
                            temp_text = temp_text.replace(trigger, "", 1).strip()
                            break # Assume only one trigger is used
                    
                    # Process the remaining text
                    if len(temp_text) > 2:
                        response = self.get_ai_response(temp_text)
                        self.speak(response)
                    else:
                        self.speak("Did you call my name? What's up?")
                
        except KeyboardInterrupt:
            self.speak("Goodbye!")
        finally:
            self.stop()


# Usage - add your RentCast API key
api_key = "key"
rentcast_api_key = "key"  

assistant = StreamAIAssistant(api_key, rentcast_api_key)
assistant.start_conversation()