export type UserRole = 'customer' | 'staff' | 'admin';

export interface UserSummary {
  id: string;
  email: string;
  fullName: string;
  role: UserRole;
}

export interface ApiHealthResponse {
  status: 'ok';
  service: string;
  version: string;
}

export const categoryTaxonomy = [
  ['hair-styling', 'Coafor și hairstyling', 'Hair salon and styling'],
  ['barber', 'Frizerie și barber shop', 'Barber shop'],
  ['nails', 'Unghii cu gel - Nails', 'Gel nails'],
  ['cosmetics', 'Cosmetică', 'Cosmetics and skincare'],
  ['brows', 'Laminare și stilizare sprâncene', 'Brow lamination and styling'],
  ['laser-hair-removal', 'Epilare definitivă', 'Permanent hair removal'],
  ['body-treatments', 'Tratamente și remodelare corporală', 'Body treatments and contouring'],
  ['medical-aesthetics', 'Estetică medicală și injectabile', 'Medical aesthetics and injectables'],
  ['massage', 'Masaj', 'Massage'],
  ['micropigmentation', 'Micropigmentare', 'Micropigmentation'],
  ['lashes', 'Extensii gene - Lashes', 'Lash extensions'],
  ['makeup', 'Makeup', 'Makeup'],
  ['other', 'Alte servicii', 'Other services'],
] as const;
