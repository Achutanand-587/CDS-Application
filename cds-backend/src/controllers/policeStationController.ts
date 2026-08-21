import { Request, Response } from 'express';
import { PoliceStation } from '../models/PoliceStation';
import { policeStationSchema } from './validators';

export const createStation = async (req: Request, res: Response) => {
  try {
    const validationResult = policeStationSchema.safeParse(req.body);
    if (!validationResult.success) {
      return res.status(400).json({ error: validationResult.error.errors });
    }

    const station = await PoliceStation.create(validationResult.data);
    return res.status(201).json(station);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const getStations = async (req: Request, res: Response) => {
  try {
    const stations = await PoliceStation.find();
    return res.json(stations);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const getStationById = async (req: Request, res: Response) => {
  try {
    const station = await PoliceStation.findById(req.params.id);
    if (!station) {
      return res.status(404).json({ error: 'Police Station not found' });
    }
    return res.json(station);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const updateStation = async (req: Request, res: Response) => {
  try {
    const station = await PoliceStation.findByIdAndUpdate(req.params.id, req.body, { new: true });
    if (!station) {
      return res.status(404).json({ error: 'Police Station not found' });
    }
    return res.json(station);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const deleteStation = async (req: Request, res: Response) => {
  try {
    const station = await PoliceStation.findByIdAndDelete(req.params.id);
    if (!station) {
      return res.status(404).json({ error: 'Police Station not found' });
    }
    return res.status(204).send();
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};
