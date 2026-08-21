const crypto = require('crypto');

// The shared secret key for HMAC validation. In production, keep this very secure!
const HMAC_SECRET = process.env.HMAC_SECRET || 'super_secure_secret_key_123';

function hmacAuth(req, res, next) {
    const providedSignature = req.headers['x-hmac-signature'];
    
    if (!providedSignature) {
        return res.status(401).json({ error: 'Missing HMAC signature' });
    }

    const payloadString = JSON.stringify(req.body);
    const expectedSignature = crypto
        .createHmac('sha256', HMAC_SECRET)
        .update(payloadString)
        .digest('hex');

    if (providedSignature !== expectedSignature) {
        return res.status(403).json({ error: 'Invalid HMAC signature' });
    }

    next();
}

module.exports = hmacAuth;
