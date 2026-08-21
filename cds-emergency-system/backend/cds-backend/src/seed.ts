import mongoose from 'mongoose';
import bcrypt from 'bcrypt';
import dotenv from 'dotenv';

dotenv.config();

// Simple seed script — does not import from src/config to avoid Zod validation requirements
const MONGODB_URI = process.env.MONGODB_URI || 'mongodb://127.0.0.1:27017/cds_backend';

// Hyderabad, India center point
const CENTER_LAT = 17.385;
const CENTER_LNG = 78.4867;

const hospitals = [
  { name: 'Apollo Hospital, Jubilee Hills', location: { type: 'Point', coordinates: [78.4072, 17.4326] }, capacity: { icu_beds: 50, general_beds: 200 }, contact: '+91-40-23607777', active: true },
  { name: 'NIMS Hospital', location: { type: 'Point', coordinates: [78.4744, 17.3950] }, capacity: { icu_beds: 80, general_beds: 500 }, contact: '+91-40-23390000', active: true },
  { name: 'Yashoda Hospital, Secunderabad', location: { type: 'Point', coordinates: [78.4983, 17.4399] }, capacity: { icu_beds: 40, general_beds: 300 }, contact: '+91-40-45678901', active: true },
  { name: 'Care Hospital, Banjara Hills', location: { type: 'Point', coordinates: [78.4482, 17.4156] }, capacity: { icu_beds: 35, general_beds: 150 }, contact: '+91-40-30418888', active: true },
  { name: 'Gandhi Hospital', location: { type: 'Point', coordinates: [78.4867, 17.3984] }, capacity: { icu_beds: 60, general_beds: 800 }, contact: '+91-40-27505566', active: true },
  { name: 'Osmania General Hospital', location: { type: 'Point', coordinates: [78.4798, 17.3713] }, capacity: { icu_beds: 45, general_beds: 600 }, contact: '+91-40-24600146', active: true },
  { name: 'Kamineni Hospital, LB Nagar', location: { type: 'Point', coordinates: [78.5522, 17.3457] }, capacity: { icu_beds: 30, general_beds: 200 }, contact: '+91-40-24022222', active: true },
  { name: 'Continental Hospital, Gachibowli', location: { type: 'Point', coordinates: [78.3421, 17.4401] }, capacity: { icu_beds: 55, general_beds: 250 }, contact: '+91-40-67000000', active: true },
  { name: 'AIG Hospital, Gachibowli', location: { type: 'Point', coordinates: [78.3513, 17.4340] }, capacity: { icu_beds: 42, general_beds: 180 }, contact: '+91-40-49494949', active: true },
  { name: 'Star Hospital, Banjara Hills', location: { type: 'Point', coordinates: [78.4339, 17.4234] }, capacity: { icu_beds: 28, general_beds: 120 }, contact: '+91-40-44777777', active: true },
];

const policeStations = [
  { name: 'Banjara Hills Police Station', location: { type: 'Point', coordinates: [78.4410, 17.4145] }, jurisdiction: 'Banjara Hills', contact: '+91-40-27853506' },
  { name: 'Jubilee Hills Police Station', location: { type: 'Point', coordinates: [78.4105, 17.4310] }, jurisdiction: 'Jubilee Hills', contact: '+91-40-23541254' },
  { name: 'Panjagutta Police Station', location: { type: 'Point', coordinates: [78.4512, 17.4289] }, jurisdiction: 'Panjagutta', contact: '+91-40-27854830' },
  { name: 'Nampally Police Station', location: { type: 'Point', coordinates: [78.4738, 17.3883] }, jurisdiction: 'Nampally', contact: '+91-40-24612345' },
  { name: 'Secunderabad Police Station', location: { type: 'Point', coordinates: [78.4983, 17.4340] }, jurisdiction: 'Secunderabad', contact: '+91-40-27901825' },
  { name: 'LB Nagar Police Station', location: { type: 'Point', coordinates: [78.5482, 17.3501] }, jurisdiction: 'LB Nagar', contact: '+91-40-24020025' },
  { name: 'Gachibowli Police Station', location: { type: 'Point', coordinates: [78.3489, 17.4375] }, jurisdiction: 'Gachibowli', contact: '+91-40-23000125' },
  { name: 'Madhapur Police Station', location: { type: 'Point', coordinates: [78.3875, 17.4486] }, jurisdiction: 'Madhapur', contact: '+91-40-23112233' },
];

const authUsers = [
  { email: 'admin@cds.local', password: 'admin123', role: 'admin', entity_id: 'system' },
];

async function seed() {
  console.log('🌱 Connecting to MongoDB...');
  await mongoose.connect(MONGODB_URI);

  const db = mongoose.connection.db!;

  // Drop existing collections
  const collections = ['hospitals', 'policestations', 'authusers'];
  for (const col of collections) {
    try { await db.dropCollection(col); } catch { /* may not exist */ }
  }

  // Seed hospitals
  const hospitalCol = db.collection('hospitals');
  const insertedHospitals = await hospitalCol.insertMany(
    hospitals.map((h) => ({ ...h, createdAt: new Date(), updatedAt: new Date() }))
  );
  console.log(`✅ Inserted ${hospitals.length} hospitals`);

  // Create 2dsphere index
  await hospitalCol.createIndex({ location: '2dsphere' });

  // Seed police stations
  const policeCol = db.collection('policestations');
  await policeCol.insertMany(
    policeStations.map((p) => ({ ...p, createdAt: new Date(), updatedAt: new Date() }))
  );
  console.log(`✅ Inserted ${policeStations.length} police stations`);
  await policeCol.createIndex({ location: '2dsphere' });

  // Seed auth users — assign first hospital to the hospital auth user
  const hospitalIds = Object.values(insertedHospitals.insertedIds);
  const allAuthUsers = [
    ...authUsers,
    { email: 'apollo@cds.local', password: 'hospital123', role: 'hospital', entity_id: hospitalIds[0].toString() },
    { email: 'nims@cds.local', password: 'hospital123', role: 'hospital', entity_id: hospitalIds[1].toString() },
    { email: 'police.bh@cds.local', password: 'police123', role: 'police', entity_id: 'banjara_hills' },
  ];

  const authCol = db.collection('authusers');
  for (const user of allAuthUsers) {
    const password_hash = await bcrypt.hash(user.password, 10);
    await authCol.insertOne({
      email: user.email,
      password_hash,
      role: user.role,
      entity_id: user.entity_id,
      active: true,
      createdAt: new Date(),
      updatedAt: new Date(),
    });
  }
  console.log(`✅ Inserted ${allAuthUsers.length} auth users`);

  console.log('\n📍 Seed data centered around Hyderabad, India');
  console.log(`   Center: ${CENTER_LAT}°N, ${CENTER_LNG}°E`);
  console.log('\n🔑 Auth credentials:');
  console.log('   admin@cds.local / admin123 (admin)');
  console.log('   apollo@cds.local / hospital123 (hospital)');
  console.log('   nims@cds.local / hospital123 (hospital)');
  console.log('   police.bh@cds.local / police123 (police)');

  await mongoose.disconnect();
  console.log('\n✅ Seed complete!');
}

seed().catch((err) => {
  console.error('❌ Seed failed:', err);
  process.exit(1);
});
