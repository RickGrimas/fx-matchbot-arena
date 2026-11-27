import { apiClient } from './client';

export async function fetchMyReferralsApi() {
  const res = await apiClient.get('/users/referrals/my');
  return res.data;
}

export async function claimReferralMilestoneApi(milestoneTarget) {
  const res = await apiClient.post(`/users/referrals/claim/${milestoneTarget}`);
  return res.data;
}
