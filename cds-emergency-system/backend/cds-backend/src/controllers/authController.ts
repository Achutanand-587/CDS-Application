import { Request, Response } from 'express';
import bcrypt from 'bcrypt';
import jwt from 'jsonwebtoken';
import { AuthUser } from '../models/AuthUser';
import { loginSchema, registerSchema } from './validators';
import { env } from '../config/env';

export const login = async (req: Request, res: Response) => {
  try {
    const validationResult = loginSchema.safeParse(req.body);
    if (!validationResult.success) {
      return res.status(400).json({ error: validationResult.error.errors });
    }

    const { email, password } = validationResult.data;

    const user = await AuthUser.findOne({ email });
    if (!user) {
      return res.status(401).json({ error: 'Invalid credentials' });
    }

    const isMatch = await bcrypt.compare(password, user.password_hash);
    if (!isMatch) {
      return res.status(401).json({ error: 'Invalid credentials' });
    }

    const token = jwt.sign(
      { userId: user._id, role: user.role, entityId: user.entity_id },
      env.JWT_SECRET || 'secret',
      { expiresIn: '1d' }
    );

    return res.json({ token, role: user.role, entityId: user.entity_id });
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const register = async (req: Request, res: Response) => {
  try {
    const validationResult = registerSchema.safeParse(req.body);
    if (!validationResult.success) {
      return res.status(400).json({ error: validationResult.error.errors });
    }

    const { email, password, role, entity_id } = validationResult.data;

    const existingUser = await AuthUser.findOne({ email });
    if (existingUser) {
      return res.status(409).json({ error: 'Email already in use' });
    }

    const salt = await bcrypt.genSalt(10);
    const hashedPassword = await bcrypt.hash(password, salt);

    const newUser = await AuthUser.create({
      email,
      password_hash: hashedPassword,
      role,
      entity_id
    });

    return res.status(201).json({ success: true, userId: newUser._id });
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};
