import { Button, Card } from "../ui";

export function LegalPage({ doc, onBack }) {
  const isPrivacy = doc === "privacy";

  return (
    <article className="app-legal-page" aria-labelledby="app-legal-title">
      {onBack ? (
        <div className="app-legal-topbar">
          <Button type="button" variant="secondary" size="small" onClick={onBack}>
            ← Back to marketplace
          </Button>
        </div>
      ) : null}

      <Card>
        <div className="app-legal-content">
          <h1 id="app-legal-title" className="app-legal-title">
            {isPrivacy ? "Privacy Policy" : "Terms of Service"}
          </h1>
          <p className="app-legal-updated">
            Effective Date: December 29, 2026 · YeneGebeya Community Marketplace
          </p>

          {isPrivacy ? (
            <>
              <p>
                YeneGebeya (&quot;we&quot;, &quot;our&quot;, or &quot;the platform&quot;) is
                committed to protecting your privacy while helping neighbors buy, give away, and
                exchange items safely in person. This Privacy Policy explains what information we
                collect, how we use it, what is visible to other users, and the choices you have
                over your account data.
              </p>

              <h2>1. Information We Collect</h2>
              <ul>
                <li>
                  <strong>Account &amp; Registration Information:</strong> When you create an
                  account, we collect your full name, email address, and a cryptographic hash of
                  your password. We never store your plaintext password.
                </li>
                <li>
                  <strong>Optional Profile Information:</strong> You may choose to set a public
                  display name, neighborhood/area, short bio, and profile photo.
                </li>
                <li>
                  <strong>Listings &amp; Community Content:</strong> We store the titles,
                  descriptions, prices, condition, categories, neighborhood areas, photos, exchange
                  proposals, giveaway interests, comments, and community feed posts you publish.
                </li>
                <li>
                  <strong>Messages &amp; Notifications:</strong> Direct messages between buyers,
                  sellers, and exchangers, along with platform notifications (such as exchange
                  updates, giveaway selections, or moderation notices), are stored to deliver the
                  messaging experience.
                </li>
                <li>
                  <strong>Safety &amp; Moderation Records:</strong> If you submit a report or if
                  content is reviewed by a moderator, we record the report reason, optional details,
                  and moderation actions for community safety and auditability.
                </li>
                <li>
                  <strong>Security Logs:</strong> Failed sign-in timestamps and attempt counts are
                  tracked temporarily to protect accounts against brute-force login attempts.
                </li>
              </ul>

              <h2>2. How We Use Your Information</h2>
              <ul>
                <li>To create and authenticate your account and maintain your active session.</li>
                <li>
                  To display listings, search/filter results, giveaways, exchanges, and community
                  posts.
                </li>
                <li>
                  To enable direct in-app messaging so members can coordinate local meetups.
                </li>
                <li>
                  To investigate reports, enforce our Terms of Service, and prevent fraud or abuse.
                </li>
                <li>
                  To send in-app notifications relevant to your listings, exchanges, giveaways, and
                  account status.
                </li>
              </ul>

              <h2>3. What Other Users Can See</h2>
              <p>
                Your <strong>email address is private</strong> and is never displayed on public
                listings, community posts, comments, or public user profile pages. Other members
                only see your display name, profile photo, selected neighborhood/area, public bio,
                and summary activity counts (listings, exchanges, and giveaways).
              </p>

              <h2>4. Payments &amp; Financial Data</h2>
              <p>
                YeneGebeya does not process online payments, collect bank card numbers, or hold
                funds in escrow. All sales, giveaways, and swaps are arranged directly between
                members in person.
              </p>

              <h2>5. Data Storage &amp; Local Session Tokens</h2>
              <p>
                Your browser stores your authentication token locally (in <code>localStorage</code>
                ) so you remain signed in across page reloads. Signing out clears this token from
                your browser. Uploaded listing and profile images are stored on the platform media
                storage and served to display items on the marketplace.
              </p>

              <h2>6. Your Rights &amp; Controls</h2>
              <ul>
                <li>
                  You can view and update your display name, area, bio, and profile photo at any
                  time from your Profile page.
                </li>
                <li>You can change your password at any time from your Profile page.</li>
                <li>
                  You can edit or withdraw your active listings, cancel pending exchange proposals,
                  or withdraw giveaway interests.
                </li>
                <li>
                  You may request account review or report privacy/safety concerns to platform
                  administrators via the in-app reporting tools.
                </li>
              </ul>

              <h2>7. Policy Updates</h2>
              <p>
                We may update this Privacy Policy as YeneGebeya evolves. When material changes are
                made, the updated effective date will be posted at the top of this page.
              </p>
            </>
          ) : (
            <>
              <p>
                Welcome to YeneGebeya. By creating an account or using our marketplace, community
                feed, giveaways, exchanges, or messaging features, you agree to these Terms of
                Service and our Privacy Policy. If you do not agree, please do not use the platform.
              </p>

              <h2>1. Platform Purpose &amp; Scope</h2>
              <p>
                YeneGebeya is a local community marketplace designed for neighbors to buy, sell, give
                away, and exchange physical goods in person. YeneGebeya acts solely as a venue to
                connect members; we do not take possession of items, inspect quality, guarantee
                authenticity, process payments, or provide shipping/delivery services.
              </p>

              <h2>2. Eligibility &amp; Account Responsibilities</h2>
              <ul>
                <li>You must provide accurate registration details and keep your password secure.</li>
                <li>You are responsible for all activity carried out through your account.</li>
                <li>
                  You may not impersonate another person or create multiple accounts to evade a
                  suspension.
                </li>
              </ul>

              <h2>3. Listing Rules &amp; Honest Descriptions</h2>
              <ul>
                <li>
                  Only list items you legally own and have the right to sell, give away, or swap.
                </li>
                <li>
                  Describe item condition, defects, price (in ETB for sales), and swap preferences
                  honestly.
                </li>
                <li>Mark or withdraw listings promptly once an item is no longer available.</li>
              </ul>

              <h2>4. Prohibited Items &amp; Conduct</h2>
              <p>You agree not to post, promote, or exchange any of the following:</p>
              <ul>
                <li>
                  Illegal goods, stolen property, weapons, explosives, or controlled substances.
                </li>
                <li>Counterfeit products, fraudulent schemes, or deceptive listings.</li>
                <li>Spam, repetitive duplicate listings, or unsolicited commercial advertising.</li>
                <li>
                  Harassment, hate speech, threats, or abusive comments/messages toward other
                  members.
                </li>
              </ul>

              <h2>5. Safe In-Person Transactions</h2>
              <p>
                All exchanges, giveaways, and purchases happen offline between members. For your
                safety, always meet in a well-lit, busy public place, bring a friend when
                appropriate, and inspect items thoroughly before handing over cash or swapping
                goods.
              </p>

              <h2>6. Reporting &amp; Moderation</h2>
              <p>
                Members can report listings, community posts, comments, or accounts that violate
                these Terms. YeneGebeya administrators review reports and reserve the right to
                remove violating content, issue warnings, or suspend/reinstate accounts at their
                discretion to protect community trust and safety.
              </p>

              <h2>7. Limitation of Liability</h2>
              <p>
                YeneGebeya is provided on an &quot;as is&quot; and &quot;as available&quot; basis.
                To the fullest extent permitted by law, YeneGebeya is not liable for any disputes,
                losses, damages, or injuries arising from interactions or offline transactions
                between users.
              </p>

              <h2>8. Changes to These Terms</h2>
              <p>
                We may revise these Terms of Service from time to time. Continued use of YeneGebeya
                after updated Terms are posted constitutes acceptance of the revised Terms.
              </p>
            </>
          )}
        </div>
      </Card>
    </article>
  );
}
