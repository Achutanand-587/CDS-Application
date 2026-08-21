import { logger } from '../../src/utils/logger';

describe('Logger', () => {
  beforeEach(() => {
    jest.spyOn(console, 'log').mockImplementation();
    jest.spyOn(console, 'warn').mockImplementation();
    jest.spyOn(console, 'error').mockImplementation();
    jest.spyOn(console, 'debug').mockImplementation();
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('should log info messages', () => {
    logger.info('test message');
    expect(console.log).toHaveBeenCalledTimes(1);
    expect((console.log as jest.Mock).mock.calls[0][0]).toContain('[INFO] test message');
  });

  it('should log warn messages', () => {
    logger.warn('warning message');
    expect(console.warn).toHaveBeenCalledTimes(1);
  });

  it('should log error messages', () => {
    logger.error('error message');
    expect(console.error).toHaveBeenCalledTimes(1);
  });

  it('should redact PII fields', () => {
    logger.info('user data', {
      name: 'John Doe',
      mobile: '+91-9876543210',
      blood_group: 'O+',
      id: '12345',
    });

    const loggedMessage = (console.log as jest.Mock).mock.calls[0][0];
    expect(loggedMessage).toContain('[REDACTED]');
    expect(loggedMessage).not.toContain('John Doe');
    expect(loggedMessage).not.toContain('+91-9876543210');
    expect(loggedMessage).not.toContain('O+');
    expect(loggedMessage).toContain('12345'); // Non-PII should not be redacted
  });

  it('should redact nested PII', () => {
    logger.info('nested', {
      passenger: {
        name: 'Jane Doe',
        emergency_contact: '+91-1234567890',
        age: 25,
      },
    });

    const loggedMessage = (console.log as jest.Mock).mock.calls[0][0];
    expect(loggedMessage).toContain('[REDACTED]');
    expect(loggedMessage).not.toContain('Jane Doe');
    expect(loggedMessage).toContain('25'); // age is not PII
  });

  it('should redact PII in arrays', () => {
    logger.info('array', {
      passengers: [
        { name: 'Person 1', age: 20 },
        { name: 'Person 2', age: 30 },
      ],
    });

    const loggedMessage = (console.log as jest.Mock).mock.calls[0][0];
    expect(loggedMessage).not.toContain('Person 1');
    expect(loggedMessage).not.toContain('Person 2');
  });
});
