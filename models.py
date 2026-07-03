from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), nullable=False, default='tourist') # 'tourist', 'guide', 'admin'
    
    chat_histories = db.relationship('ChatHistory', backref='user', lazy=True, cascade="all, delete-orphan")
    guide_profile = db.relationship('GuideProfile', backref='user', uselist=False, cascade="all, delete-orphan")
    bookings_made = db.relationship('Booking', foreign_keys='Booking.tourist_id', backref='tourist', lazy=True)
    reviews_left = db.relationship('Review', foreign_keys='Review.author_id', backref='author', lazy=True)

class ChatHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.Text, nullable=False)
    is_user_message = db.Column(db.Boolean, nullable=False)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class GuideProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    bio = db.Column(db.Text)
    location = db.Column(db.String(100))
    languages = db.Column(db.String(200))
    expertise = db.Column(db.String(200))
    profile_picture_url = db.Column(db.String(200), default='/static/images/default_avatar.png')
    is_verified = db.Column(db.Boolean, default=False)
    
    bookings_received = db.relationship('Booking', foreign_keys='Booking.guide_id', backref='guide', lazy=True)
    reviews = db.relationship('Review', foreign_keys='Review.guide_id', backref='guide_reviewed', lazy=True)

    def avg_rating(self):
        if not self.reviews: return 0
        return round(sum(review.rating for review in self.reviews) / len(self.reviews), 1)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tourist_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    guide_id = db.Column(db.Integer, db.ForeignKey('guide_profile.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')
    review = db.relationship('Review', backref='booking', uselist=False, cascade="all, delete-orphan")

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False, unique=True)
    guide_id = db.Column(db.Integer, db.ForeignKey('guide_profile.id'), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)