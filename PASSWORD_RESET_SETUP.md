# Password Reset Setup Guide

This guide will help you configure the forgot password functionality using Gmail SMTP.

## Gmail SMTP Configuration

### Step 1: Enable 2-Factor Authentication
1. Go to your Google Account settings
2. Navigate to Security
3. Enable 2-Factor Authentication if not already enabled

### Step 2: Generate App Password
1. In Google Account settings, go to Security
2. Under "2-Step Verification", click on "App passwords"
3. Select "Mail" as the app
4. Select "Other" as the device and enter "SmartWaste Django App"
5. Copy the generated 16-character password

### Step 3: Update Django Settings
Edit `smartwasteproject/settings.py` and update the email configuration:

```python
# Email Configuration for Gmail SMTP
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'  # Replace with your Gmail address
EMAIL_HOST_PASSWORD = 'your-16-char-app-password'  # Replace with your App Password
DEFAULT_FROM_EMAIL = 'your-email@gmail.com'  # Replace with your Gmail address
```

### Step 4: Test the Configuration
1. Start your Django development server: `python manage.py runserver`
2. Go to the login page: `http://127.0.0.1:8000/login/`
3. Click "Reset it here" link
4. Enter a valid email address from your database
5. Check the email inbox for the reset link

## Features Implemented

### 1. Password Reset Flow
- **Step 1**: User enters email on password reset page
- **Step 2**: System sends email with reset link (valid for 1 hour)
- **Step 3**: User clicks link and sets new password
- **Step 4**: User is redirected to login page

### 2. Security Features
- Email validation (checks if user exists)
- Secure token generation with expiration
- Password strength validation
- CSRF protection on all forms

### 3. User Experience
- Beautiful, responsive templates
- Clear error messages
- Success confirmations
- Helpful instructions at each step

### 4. Email Template
- Professional HTML email design
- Clear call-to-action button
- Security information
- Fallback text link

## URL Endpoints

- `/password-reset/` - Request password reset
- `/password-reset/done/` - Confirmation page
- `/password-reset/confirm/<uidb64>/<token>/` - Set new password
- `/password-reset/complete/` - Success page

## Troubleshooting

### Common Issues

1. **"SMTP Authentication failed"**
   - Make sure you're using an App Password, not your regular Gmail password
   - Verify 2-Factor Authentication is enabled

2. **"No account found with this email address"**
   - Check if the email exists in your User model
   - Ensure the email field is properly populated

3. **"Invalid reset link"**
   - Links expire after 1 hour
   - Links can only be used once
   - Check if the link was copied correctly

4. **Email not received**
   - Check spam/junk folder
   - Verify Gmail SMTP settings
   - Check Django logs for email sending errors

### Testing with Django Shell

```python
# Test email sending
from django.core.mail import send_mail
from django.conf import settings

send_mail(
    'Test Email',
    'This is a test email from SmartWaste.',
    settings.DEFAULT_FROM_EMAIL,
    ['test@example.com'],
    fail_silently=False,
)
```

## Production Considerations

1. **Environment Variables**: Store email credentials in environment variables
2. **Email Service**: Consider using a dedicated email service like SendGrid or AWS SES
3. **Rate Limiting**: Implement rate limiting for password reset requests
4. **Logging**: Add proper logging for password reset attempts
5. **Monitoring**: Monitor failed password reset attempts for security

## Security Notes

- Password reset tokens expire after 1 hour
- Tokens are single-use only
- Email addresses are validated before sending
- All forms include CSRF protection
- Password strength validation is enforced
