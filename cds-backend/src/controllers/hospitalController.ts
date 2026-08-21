import { Request, Response } from 'express';
import { Hospital } from '../models/Hospital';
import { hospitalSchema } from './validators';

export const createHospital = async (req: Request, res: Response) => {
  try {
    const validationResult = hospitalSchema.safeParse(req.body);
    if (!validationResult.success) {
      return res.status(400).json({ error: validationResult.error.errors });
    }

    const hospital = await Hospital.create(validationResult.data);
    return res.status(201).json(hospital);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const getHospitals = async (req: Request, res: Response) => {
  try {
    const hospitals = await Hospital.find();
    return res.json(hospitals);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const getHospitalById = async (req: Request, res: Response) => {
  try {
    const hospital = await Hospital.findById(req.params.id);
    if (!hospital) {
      return res.status(404).json({ error: 'Hospital not found' });
    }
    return res.json(hospital);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const updateHospital = async (req: Request, res: Response) => {
  try {
    const hospital = await Hospital.findByIdAndUpdate(req.params.id, req.body, { new: true });
    if (!hospital) {
      return res.status(404).json({ error: 'Hospital not found' });
    }
    return res.json(hospital);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const deleteHospital = async (req: Request, res: Response) => {
  try {
    const hospital = await Hospital.findByIdAndDelete(req.params.id);
    if (!hospital) {
      return res.status(404).json({ error: 'Hospital not found' });
    }
    return res.status(204).send();
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};
